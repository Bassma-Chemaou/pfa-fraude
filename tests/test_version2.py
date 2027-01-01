"""
Tests de la version 2 : profils Expert technique et Client, Espace client, page Modèle IA,
migration sans perte, analyse temporelle (solde d'un compte, filtre par type).

Lancement : python -m pytest tests -v
"""
import asyncio
import importlib
import sqlite3

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

MDP = {"admin": "Admin2026!", "analyste": "Analyste2026!", "expert": "Expert2026!",
       "C1": "Client2026!", "C2": "Client2026!"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PFA_BASE", str(tmp_path / "test.db"))
    import backend.config, backend.base, backend.api
    for m in (backend.config, backend.base, backend.api):
        importlib.reload(m)
    from backend.base import connexion, creer_tables
    from backend.utilisateurs import creer_utilisateur
    conn = connexion()
    creer_tables(conn)
    for c in ("C1", "C2", "D1"):
        conn.execute("INSERT INTO comptes VALUES (?, ?, ?, ?)", (c, f"Client {c}", None, None))
    # C1 envoie deux opérations (une suspecte), C2 une opération suspecte
    for i, (step, em, dest, montant, av, ap) in enumerate([(400, "C1", "D1", 5000, 9000, 4000),
                                                          (401, "C1", "D1", 4000, 4000, 0),
                                                          (401, "C2", "D1", 700, 700, 0)], start=1):
        conn.execute("INSERT INTO transactions (id, step, date_heure, type, montant, compte_emetteur, compte_destinataire, "
                     "solde_avant_emetteur, solde_apres_emetteur, solde_avant_dest, solde_apres_dest, fraude_reelle, traitee) "
                     "VALUES (?, ?, ?, 'TRANSFER', ?, ?, ?, ?, ?, 0, ?, 0, 1)",
                     (i, step, f"2026-01-17T{step - 385:02d}:00", montant, em, dest, av, ap, montant * i))
    for i, statut in [(1, "Normale"), (2, "Suspecte"), (3, "Suspecte")]:
        conn.execute("INSERT INTO predictions VALUES (?, ?, ?, ?, NULL, 'test', '2026-01-01')",
                     (i, 0.1 if statut == "Normale" else 0.9, "Faible" if statut == "Normale" else "Modéré", statut))
    conn.execute("INSERT INTO alertes (id, date_creation, id_transaction, niveau, motifs, comptes) VALUES (1, 'x', 2, 'Modéré', '[]', '[\"C1\",\"D1\"]')")
    conn.execute("INSERT INTO alertes (id, date_creation, id_transaction, niveau, motifs, comptes) VALUES (2, 'x', 3, 'Modéré', '[]', '[\"C2\",\"D1\"]')")
    conn.commit()
    creer_utilisateur(conn, "admin", "Admin", MDP["admin"], "Administrateur")
    creer_utilisateur(conn, "analyste", "Analyste", MDP["analyste"], "Analyste")
    creer_utilisateur(conn, "expert", "Expert", MDP["expert"], "Expert technique")
    creer_utilisateur(conn, "C1", "Client C1", MDP["C1"], "Client")
    creer_utilisateur(conn, "C2", "Client C2", MDP["C2"], "Client")
    conn.close()
    with TestClient(backend.api.app) as c:
        yield c


def h(client, nom):
    r = client.post("/api/auth/connexion", data={"username": nom, "password": MDP[nom]})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# ---------------------------------------------------------------------------
# Profils et droits
# ---------------------------------------------------------------------------
def test_page_modele_ia_reservee_a_l_expert(client):
    r = client.get("/api/modele", headers=h(client, "expert"))
    assert r.status_code == 200
    d = r.json()
    assert {"donnees", "metriques", "algorithmes", "experiences", "modele_final", "explicabilite", "assistant"} <= set(d)
    assert len(d["algorithmes"]["candidats"]) == 3                      # régression logistique, RF, XGBoost
    assert len(d["modele_final"]["variables"]) == 13
    assert d["assistant"]["outils"]                                     # structure de l'agent LLM
    for nom in ("admin", "analyste", "C1"):
        assert client.get("/api/modele", headers=h(client, nom)).status_code == 403


def test_evaluation_passee_de_l_admin_a_l_expert(client):
    assert client.get("/api/statistiques/evaluation", headers=h(client, "expert")).status_code == 200
    assert client.get("/api/statistiques/evaluation", headers=h(client, "admin")).status_code == 403


def test_seuils_modifiables_par_l_expert_vitesse_par_l_admin(client):
    assert client.put("/api/parametres/seuil_alerte", headers=h(client, "expert"), json={"valeur": "0.3"}).status_code == 200
    assert client.put("/api/parametres/seuil_alerte", headers=h(client, "admin"), json={"valeur": "0.3"}).status_code == 403
    assert client.put("/api/parametres/vitesse_simulation", headers=h(client, "admin"), json={"valeur": "2"}).status_code == 200
    assert client.put("/api/parametres/vitesse_simulation", headers=h(client, "expert"), json={"valeur": "2"}).status_code == 403


def test_le_client_n_accede_a_aucune_donnee_des_employes(client):
    hc = h(client, "C1")
    for route in ("/api/alertes", "/api/transactions", "/api/statistiques/tableau-de-bord", "/api/comptes/C2",
                  "/api/analyse-temporelle", "/api/utilisateurs", "/api/collegues"):
        assert client.get(route, headers=hc).status_code == 403, route
    assert client.get("/api/auth/moi", headers=hc).json()["role"] == "Client"


def test_l_administrateur_consulte_alertes_et_transactions(client):
    ha = h(client, "admin")
    assert client.get("/api/alertes", headers=ha).status_code == 200
    assert client.get("/api/alertes/1", headers=ha).status_code == 200
    assert client.get("/api/transactions", headers=ha).status_code == 200


def test_seul_l_analyste_decide_sur_les_alertes(client):
    for nom in ("admin", "expert"):
        r = client.post("/api/alertes/1/statut", headers=h(client, nom), json={"statut": "En cours d'analyse"})
        assert r.status_code == 403, nom
    assert client.post("/api/alertes/1/statut", headers=h(client, "analyste"),
                       json={"statut": "En cours d'analyse"}).status_code == 200
    # on ne partage une alerte qu'avec des analystes (jamais avec un client)
    assert all(c["role"] == "Analyste" for c in client.get("/api/collegues", headers=h(client, "analyste")).json())
    r = client.post("/api/alertes/1/partages", headers=h(client, "analyste"),
                    json={"destinataires": ["C2"], "type_fraude": "Autre"})
    assert r.status_code == 400


def test_compte_client_doit_exister_dans_le_jeu_de_donnees(client):
    r = client.post("/api/utilisateurs", headers=h(client, "admin"),
                    json={"nom_utilisateur": "C999", "nom_complet": "X", "mot_de_passe": "12345678", "role": "Client"})
    assert r.status_code == 400 and "identifiant de compte" in r.json()["detail"]


# ---------------------------------------------------------------------------
# Espace client
# ---------------------------------------------------------------------------
def test_le_client_voit_seulement_ses_operations_signalees(client):
    d = client.get("/api/client/operations", headers=h(client, "C1")).json()
    assert d["compte"]["id_compte"] == "C1"
    assert [o["id"] for o in d["operations"]] == [1]                    # l'alerte 2 concerne C2


def test_reponse_du_client_historisee_sans_changer_le_statut(client):
    r = client.post("/api/client/alertes/1/reponse", headers=h(client, "C1"),
                    json={"reponse": "Contestée", "commentaire": "Je n'ai fait aucun virement"})
    assert r.status_code == 200
    a = client.get("/api/alertes/1", headers=h(client, "analyste")).json()
    assert a["statut"] == "Nouvelle"                                    # l'analyste garde la décision
    assert a["reponse_client"]["reponse"] == "Contestée"
    assert any(x["action"] == "Réponse du client" for x in a["historique"])
    # une seule réponse par opération
    again = client.post("/api/client/alertes/1/reponse", headers=h(client, "C1"), json={"reponse": "Reconnue"})
    assert again.status_code == 400


def test_un_client_ne_peut_pas_repondre_pour_un_autre_compte(client):
    r = client.post("/api/client/alertes/2/reponse", headers=h(client, "C1"), json={"reponse": "Reconnue"})
    assert r.status_code == 400
    assert client.post("/api/client/alertes/1/reponse", headers=h(client, "analyste"),
                       json={"reponse": "Reconnue"}).status_code == 403


def test_tableau_de_bord_compte_les_reponses_des_clients(client):
    client.post("/api/client/alertes/2/reponse", headers=h(client, "C2"), json={"reponse": "Reconnue"})
    s = client.get("/api/statistiques/tableau-de-bord", headers=h(client, "analyste")).json()
    assert s["reponses_clients"] == {"Reconnue": 1}
    assert "notifications_envoyees" not in s


def test_les_clients_ne_recoivent_pas_le_flux_des_employes():
    from backend.temps_reel import Diffuseur

    class FauxWS:
        def __init__(self):
            self.recus = []

        async def send_json(self, m):
            self.recus.append(m)

    d, employe, client_ws = Diffuseur(), FauxWS(), FauxWS()
    d.ajouter(employe, "analyste", "Analyste")
    d.ajouter(client_ws, "C1", "Client")
    asyncio.run(d.diffuser({"type": "alerte"}))
    asyncio.run(d.envoyer_a(["C1"], {"type": "operation_a_verifier"}))
    assert [m["type"] for m in employe.recus] == ["alerte"]
    assert [m["type"] for m in client_ws.recus] == ["operation_a_verifier"]


# ---------------------------------------------------------------------------
# Analyse temporelle
# ---------------------------------------------------------------------------
def test_courbe_du_solde_d_un_compte(client):
    d = client.get("/api/analyse-temporelle?compte=C1", headers=h(client, "analyste")).json()
    ops = d["operations_du_compte"]
    assert [o["solde_apres"] for o in ops] == [4000, 0]                 # le compte est vidé
    assert [o["suspecte"] for o in ops] == [False, True]
    assert all(o["sens"] == "Envoi" for o in ops)


def test_filtre_par_type_et_comptes_actifs(client):
    hd = h(client, "analyste")
    tous = client.get("/api/analyse-temporelle", headers=hd).json()
    assert tous["comptes_actifs"][0]["compte"] == "D1"                  # D1 reçoit les 3 opérations
    vide = client.get("/api/analyse-temporelle?type=CASH_OUT", headers=hd).json()
    assert vide["serie"] == []
    assert client.get("/api/analyse-temporelle?type=XXX", headers=hd).status_code == 400


# ---------------------------------------------------------------------------
# Migration d'une base version 1
# ---------------------------------------------------------------------------
def test_migration_sans_perte(tmp_path, monkeypatch):
    chemin = tmp_path / "v1.db"
    conn = sqlite3.connect(chemin)
    conn.executescript("""
        CREATE TABLE utilisateurs (id INTEGER PRIMARY KEY AUTOINCREMENT, nom_utilisateur TEXT NOT NULL UNIQUE,
            nom_complet TEXT NOT NULL, role TEXT NOT NULL CHECK (role IN ('Administrateur', 'Analyste')),
            mot_de_passe TEXT NOT NULL, actif INTEGER NOT NULL DEFAULT 1, cree_le TEXT NOT NULL);
        INSERT INTO utilisateurs (nom_utilisateur, nom_complet, role, mot_de_passe, cree_le)
            VALUES ('admin', 'Admin', 'Administrateur', 'sel$hash', '2026-01-01');
        CREATE TABLE notifications (id INTEGER PRIMARY KEY, id_alerte INTEGER, canal TEXT, destinataire TEXT,
            message TEXT, statut_envoi TEXT, date TEXT);
    """)
    conn.commit(); conn.close()
    monkeypatch.setattr("backend.migrer_v2.CHEMIN_BASE", chemin)
    monkeypatch.setattr("backend.base.CHEMIN_BASE", chemin)
    import backend.migrer_v2 as m
    from backend.base import connexion
    c = connexion(chemin)
    c.execute("CREATE TABLE IF NOT EXISTS comptes (id_compte TEXT PRIMARY KEY, nom_client TEXT, email_client TEXT, telephone_client TEXT)")
    c.commit(); c.close()
    m.main()
    m.main()                                                            # relançable sans erreur
    c = connexion(chemin)
    roles = dict(c.execute("SELECT nom_utilisateur, role FROM utilisateurs").fetchall())
    assert roles["admin"] == "Administrateur" and roles["expert"] == "Expert technique"
    tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "notifications" not in tables and "reponses_client" in tables
