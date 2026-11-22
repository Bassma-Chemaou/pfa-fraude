"""
Tests de l'étape 8 (logique, sans serveur web) : traitement des alertes, partage, transactions,
graphe, analyse temporelle, tableau de bord, import CSV, réinitialisation.

Cahier des charges : §5.2, §6.5, §7.3, §8.4, §8.5, §10.2, scénarios 1, 3, 4, 6, 7.
"""
import json

import pytest

from backend import alertes as al, transactions as tx, statistiques as st
from backend.base import connexion, creer_tables
from backend.traitement import analyser_step, reinitialiser_analyses
from backend.utilisateurs import ErreurMetier, creer_utilisateur
from tests.test_traitement import FauxMoteur


@pytest.fixture
def conn(tmp_path, monkeypatch):
    chemin = tmp_path / "test.db"
    monkeypatch.setattr("backend.base.CHEMIN_BASE", chemin)
    c = connexion(chemin)
    creer_tables(c)
    c.execute("UPDATE parametres SET valeur = '0.3' WHERE cle = 'seuil_alerte'")
    c.execute("UPDATE parametres SET valeur = '0.99' WHERE cle = 'seuil_eleve'")
    for nom, role in [("admin", "Administrateur"), ("ana", "Analyste"), ("sara", "Analyste")]:
        creer_utilisateur(c, nom, nom.title(), "MotDePasse1", role)
    # transactions : C1 -> D1 (2 fois), C2 -> D1, D1 -> X9 ; la 3 (score 0,999) et la 2 (0,60) sont suspectes
    for i, step, orig, dest, typ, montant, fraude in [
            (1, 400, "C1", "D1", "TRANSFER", 100.0, 0), (2, 400, "C2", "D1", "TRANSFER", 5000.0, 0),
            (3, 400, "C1", "D1", "CASH_OUT", 9000.0, 1), (4, 401, "D1", "X9", "PAYMENT", 50.0, 0),
            (5, 410, "C7", "D7", "TRANSFER", 700.0, 1)]:
        c.execute("INSERT INTO transactions (id, step, date_heure, type, montant, compte_emetteur, "
                  "compte_destinataire, fraude_reelle) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                  (i, step, f"2026-01-17T{step - 384:02d}:00", typ, montant, orig, dest, fraude))
    for compte in ["C1", "C2", "D1", "X9", "C7", "D7"]:
        c.execute("INSERT INTO comptes VALUES (?, ?, ?, ?)", (compte, f"Client {compte}", f"{compte}@x.test", "0"))
    c.commit()
    for step in (400, 401):                  # l'heure 410 n'est pas encore « arrivée »
        analyser_step(c, FauxMoteur(), step)
    yield c
    c.close()


def id_alerte(conn, id_tx):
    return conn.execute("SELECT id FROM alertes WHERE id_transaction = ?", (id_tx,)).fetchone()[0]


# ----- Alertes : liste, filtres, tri -----
def test_alertes_triees_niveau_eleve_d_abord(conn):
    r = al.lister_alertes(conn)
    assert r["total"] == 2 and r["alertes"][0]["niveau"] == "Élevé"


def test_filtrer_les_alertes_par_compte_et_niveau(conn):
    assert al.lister_alertes(conn, compte="C2")["total"] == 1
    assert al.lister_alertes(conn, niveau="Modéré")["total"] == 1


def test_detail_alerte_complet(conn):
    d = al.detail_alerte(conn, id_alerte(conn, 3))
    assert d["transaction"]["montant"] == 9000.0 and d["prediction"]["score"] == 0.999
    assert d["historique"][0]["action"] == "Création" and d["motifs_modele"]


# ----- Statuts (§8.5) -----
def test_cycle_de_vie_d_une_alerte(conn):
    a = id_alerte(conn, 3)
    d = al.changer_statut(conn, a, "En cours d'analyse", "ana")
    assert d["statut"] == "En cours d'analyse" and d["assignee"] == "ana"
    d = al.changer_statut(conn, a, "Confirmée", "ana", "Le client confirme ne pas avoir fait ce retrait.")
    d = al.changer_statut(conn, a, "Clôturée", "ana")
    assert [h["nouveau_statut"] for h in d["historique"] if h["action"] == "Changement de statut"] == \
           ["En cours d'analyse", "Confirmée", "Clôturée"]


def test_transition_interdite(conn):
    a = id_alerte(conn, 3)
    with pytest.raises(ErreurMetier):
        al.changer_statut(conn, a, "Clôturée", "ana")               # Nouvelle -> Clôturée interdit


def test_confirmer_ou_rejeter_exige_un_commentaire(conn):
    with pytest.raises(ErreurMetier):
        al.changer_statut(conn, id_alerte(conn, 3), "Rejetée", "ana")


def test_commentaire(conn):
    d = al.commenter(conn, id_alerte(conn, 2), "ana", "Montant cohérent avec l'activité du client.")
    assert d["historique"][-1]["action"] == "Commentaire"


# ----- Partage avec accusé de réception -----
def test_partage_et_accuse_de_reception(conn):
    p = al.partager(conn, id_alerte(conn, 3), "ana", ["sara", "ana"], "Compte mule", "Peux-tu vérifier ?")
    assert [d["destinataire"] for d in p["destinataires"]] == ["sara"]     # pas à soi-même
    assert p["destinataires"][0]["statut"] == "Envoyé"
    assert al.mes_partages(conn, "sara")["recus"][0]["type_fraude"] == "Compte mule"
    p = al.accuser_reception(conn, p["id"], "sara", "Pris en charge")
    assert p["destinataires"][0]["statut"] == "Pris en charge" and p["destinataires"][0]["date_lecture"]


def test_partage_controles(conn):
    a = id_alerte(conn, 3)
    with pytest.raises(ErreurMetier):
        al.partager(conn, a, "ana", ["inconnu"], "Compte mule")
    with pytest.raises(ErreurMetier):
        al.partager(conn, a, "ana", ["sara"], "Type inventé")
    p = al.partager(conn, a, "ana", ["sara"], "Blanchiment")
    with pytest.raises(ErreurMetier):
        al.accuser_reception(conn, p["id"], "admin", "Reçu")                # pas destinataire


# ----- Transactions, comptes, graphe (§5.2, §6.5) -----
def test_recherche_ne_montre_que_les_transactions_analysees(conn):
    assert tx.rechercher(conn)["total"] == 4                      # la 5 (heure 410) n'est pas encore arrivée


def test_recherche_filtres_et_tri(conn):
    r = tx.rechercher(conn, compte="D1", tri="montant", ordre="desc")
    assert [t["montant"] for t in r["transactions"]] == [9000.0, 5000.0, 100.0, 50.0]
    assert tx.rechercher(conn, suspectes=True)["total"] == 2
    assert tx.rechercher(conn, type_operation="PAYMENT")["total"] == 1
    assert tx.rechercher(conn, montant_min=1000, montant_max=6000)["total"] == 1


def test_detail_et_chronologie(conn):
    d = tx.detail_transaction(conn, 3)
    assert d["alertes"] and {t["id"] for t in d["chronologie"]} == {1, 2, 3, 4}
    with pytest.raises(ErreurMetier):
        tx.detail_transaction(conn, 5)                            # pas encore analysée


def test_profil_compte(conn):
    p = tx.profil_compte(conn, "D1")
    assert p["receptions"]["nombre"] == 3 and p["receptions"]["partenaires"] == 2
    assert p["envois"]["nombre"] == 1 and len(p["alertes"]) == 2


def test_graphe_autour_d_un_compte(conn):
    g = tx.graphe(conn, "D1")
    assert {n["id"] for n in g["noeuds"]} == {"C1", "C2", "D1", "X9"}
    assert next(n for n in g["noeuds"] if n["id"] == "C1")["niveau"] == "Élevé"
    assert any(a["id_alerte"] for a in g["aretes"])              # les transferts en alerte sont repérables


# ----- Analyse temporelle et tableau de bord (§7.3) -----
def test_analyse_temporelle(conn):
    r = st.analyse_temporelle(conn, "heure")
    assert sum(p["transactions"] for p in r["serie"]) == 4
    assert sum(p["suspectes"] for p in r["serie"]) == 2
    assert st.analyse_temporelle(conn, "jour", compte="C2")["serie"][0]["transactions"] == 1


def test_tableau_de_bord_et_evaluation(conn):
    t = st.tableau_de_bord(conn)
    assert t["transactions_analysees"] == 4 and t["alertes_en_attente"] == 2
    e = st.evaluation(conn)
    assert e["fraudes_reelles"] == 1 and e["fraudes_detectees"] == 1 and e["fausses_alertes"] == 1


def test_reinitialisation(conn):
    reinitialiser_analyses(conn)
    assert conn.execute("SELECT COUNT(*) FROM alertes").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM transactions WHERE traitee = 1").fetchone()[0] == 0


# ----- Import d'un fichier CSV (scénario 1, §10.2) -----
CSV_VALIDE = """step,type,amount,nameOrig,oldbalanceOrg,newbalanceOrig,nameDest,oldbalanceDest,newbalanceDest,isFraud,isFlaggedFraud
500,TRANSFER,181.0,C100,181.0,0.0,C200,0.0,0.0,1,0
500,CASH_OUT,181.0,C200,181.0,0.0,C300,21182.0,0.0,1,0
501,PAYMENT,9839.64,C400,170136.0,160296.36,M1,0.0,0.0,0,0
""".encode()


def test_import_valide(conn):
    from backend.imports import importer_csv
    r = importer_csv(conn, CSV_VALIDE, "lot.csv", "admin")
    assert r["statut"] == "Accepté" and r["transactions"] == 3
    assert r["transactions_notees_par_le_modele"] == 2          # TRANSFER et CASH_OUT seulement
    ids = [x[0] for x in conn.execute("SELECT id FROM transactions WHERE id_import = ?", (r["id_import"],))]
    assert min(ids) == 6                                         # à la suite des transactions existantes
    v = json.loads(conn.execute("SELECT valeurs FROM variables_transactions WHERE id_transaction = 7").fetchone()[0])
    assert v["nb_transferts_meme_montant"] == 1                  # motif transfert -> retrait reconnu
    # les transactions importées sont ensuite analysées comme les autres
    nb, _ = analyser_step(conn, FauxMoteur(), 500)
    assert nb == 2


def test_import_incorrect_refuse_et_enregistre(conn):
    from backend.imports import importer_csv
    with pytest.raises(ErreurMetier):
        importer_csv(conn, b"colonne1,colonne2\n1,2\n", "mauvais.csv", "admin")
    imp = conn.execute("SELECT statut, messages FROM imports ORDER BY id DESC LIMIT 1").fetchone()
    assert imp["statut"] == "Refusé" and "manquantes" in imp["messages"]
