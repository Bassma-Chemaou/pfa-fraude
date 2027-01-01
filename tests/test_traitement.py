"""
Tests du traitement des transactions et de la simulation temps réel (sans le vrai modèle).

Cahier des charges : scénario 2 (transaction analysée), scénario 5 (alerte générée),
§8.5 (statut et historique). Version 2 : plus de SMS ni de courriel simulé au client.
"""
import asyncio
import json

import pytest

from backend.base import connexion, creer_tables
from backend.temps_reel import Simulation, etat_base
from backend.traitement import analyser_step, RANG

SCORES = {1: 0.05, 2: 0.60, 3: 0.999, 4: 0.10, 5: 0.80}   # id de transaction -> score simulé


class FauxMoteur:
    """Remplace le modèle : renvoie des scores connus d'avance."""
    def analyser(self, ids, seuil_alerte, seuil_eleve, variables_supplementaires=None):
        res = {}
        for i in ids:
            s = SCORES.get(i, 0.0)
            niveau = "Élevé" if s >= seuil_eleve else "Modéré" if s >= seuil_alerte else "Faible"
            res[i] = {"score": s, "niveau": niveau, "statut": "Normale" if niveau == "Faible" else "Suspecte",
                      "motifs": [{"texte": "Motif de test", "groupe": "Temporel", "poids_pct": 100.0}]
                      if niveau != "Faible" else None, "version": "faux"}
        return res


@pytest.fixture
def chemin_base(tmp_path, monkeypatch):
    chemin = tmp_path / "test.db"
    monkeypatch.setattr("backend.base.CHEMIN_BASE", chemin)
    conn = connexion(chemin)
    creer_tables(conn)
    conn.execute("UPDATE parametres SET valeur = '0.3' WHERE cle = 'seuil_alerte'")
    conn.execute("UPDATE parametres SET valeur = '0.99' WHERE cle = 'seuil_eleve'")
    for i, step in [(1, 400), (2, 400), (3, 400), (4, 401), (5, 401)]:
        conn.execute("INSERT INTO transactions (id, step, date_heure, type, montant, compte_emetteur, "
                     "compte_destinataire, fraude_reelle) VALUES (?, ?, '2026-01-17T15:00', 'TRANSFER', 5000, ?, 'D1', 0)",
                     (i, step, f"C{i}"))
        conn.execute("INSERT INTO comptes VALUES (?, ?, ?, ?)", (f"C{i}", f"Client C{i}", f"c{i}@client.exemple.test", "+212 600000000"))
    conn.execute("INSERT INTO structures VALUES (1, 'Changement de montant', '[\"D1\"]', '[5]', 401, 401, 5000, 'D1 reçoit 12 fois sa moyenne')")
    conn.execute("INSERT INTO structures VALUES (2, 'Concentration', '[\"A\",\"B\",\"D1\"]', '[4,5]', 401, 401, 9000, 'concentration')")
    conn.commit()
    conn.close()
    return chemin


def test_toutes_les_transactions_de_l_heure_sont_analysees(chemin_base):
    conn = connexion(chemin_base)
    nb, _ = analyser_step(conn, FauxMoteur(), 400)
    assert nb == 3
    assert conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0] == 3
    assert conn.execute("SELECT COUNT(*) FROM transactions WHERE traitee = 1").fetchone()[0] == 3


def test_alertes_seulement_pour_les_transactions_suspectes(chemin_base):
    conn = connexion(chemin_base)
    _, alertes = analyser_step(conn, FauxMoteur(), 400)
    assert sorted(a["id_transaction"] for a in alertes) == [2, 3]          # 0,05 -> pas d'alerte
    assert {a["niveau"] for a in alertes} == {"Modéré", "Élevé"}


def test_alerte_creee_au_statut_nouvelle_avec_historique(chemin_base):
    conn = connexion(chemin_base)
    analyser_step(conn, FauxMoteur(), 400)
    assert {r[0] for r in conn.execute("SELECT statut FROM alertes")} == {"Nouvelle"}
    assert conn.execute("SELECT COUNT(*) FROM historique_alertes WHERE action = 'Création'").fetchone()[0] == 2


def test_plus_aucune_notification_simulee_et_compte_client_indique(chemin_base):
    conn = connexion(chemin_base)
    _, alertes = analyser_step(conn, FauxMoteur(), 400)
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert "notifications" not in tables
    assert conn.execute("SELECT COUNT(*) FROM historique_alertes WHERE action LIKE '%otification%'").fetchone()[0] == 0
    # le titulaire du compte émetteur est indiqué : il pourra répondre depuis son Espace client
    assert {a["compte_client"] for a in alertes} == {"C2", "C3"}


def test_une_heure_n_est_jamais_analysee_deux_fois(chemin_base):
    conn = connexion(chemin_base)
    analyser_step(conn, FauxMoteur(), 400)
    nb, alertes = analyser_step(conn, FauxMoteur(), 400)
    assert nb == 0 and alertes == []
    assert conn.execute("SELECT COUNT(*) FROM alertes").fetchone()[0] == 2


def test_structure_jointe_comme_contexte_sans_creer_d_alerte(chemin_base):
    """Un « changement de montant » enrichit l'alerte de la transaction, il ne crée pas d'alerte seul."""
    conn = connexion(chemin_base)
    _, alertes = analyser_step(conn, FauxMoteur(), 401)
    assert not any("id_structure" in a for a in alertes)
    motifs = json.loads(conn.execute("SELECT motifs FROM alertes WHERE id_transaction = 5").fetchone()[0])
    assert any(m["groupe"] == "Structure" and "12 fois" in m["texte"] for m in motifs)


def test_alerte_de_groupe_pour_un_cycle(chemin_base):
    conn = connexion(chemin_base)
    conn.execute("INSERT INTO structures VALUES (3, 'Transferts circulaires', '[\"A\",\"B\",\"C\"]', "
                 "'[4,5]', 401, 401, 9000, 'Cycle : A → B → C → A')")
    conn.commit()
    _, alertes = analyser_step(conn, FauxMoteur(), 401)
    groupes = [a for a in alertes if "id_structure" in a]
    assert len(groupes) == 1 and groupes[0]["id_structure"] == 3


def test_preanalyse_et_etat(chemin_base):
    sim = Simulation(diffuseur=None, fabrique_moteur=FauxMoteur)
    r = sim.preanalyser(400, "admin")
    assert r["transactions_analysees"] == 3
    conn = connexion(chemin_base)
    assert etat_base(conn)["prochain_step"] == 401


class FauxDiffuseur:
    def __init__(self):
        self.messages = []

    async def diffuser(self, message):
        self.messages.append(message)

    async def envoyer_a(self, utilisateurs, message):
        self.messages.append({**message, "a": list(utilisateurs)})


def test_simulation_diffuse_les_alertes_puis_s_arrete(chemin_base):
    conn = connexion(chemin_base)
    conn.execute("UPDATE parametres SET valeur = '100' WHERE cle = 'vitesse_simulation'")
    conn.commit()
    d = FauxDiffuseur()
    sim = Simulation(d, FauxMoteur)

    async def scenario():
        await sim.demarrer()
        await asyncio.wait_for(sim.tache, timeout=10)

    asyncio.run(scenario())
    types = [m["type"] for m in d.messages]
    assert types.count("step") == 2 and types[-1] == "fin_simulation"
    assert sum(1 for m in d.messages if m["type"] == "alerte") == 3   # 2 (heure 400) + 1 (heure 401)
    # chaque client concerné est prévenu dans son espace, et lui seul
    a_verifier = [m for m in d.messages if m["type"] == "operation_a_verifier"]
    assert sorted(m["a"][0] for m in a_verifier) == ["C2", "C3", "C5"]


def test_une_heure_avec_beaucoup_de_transactions(chemin_base):
    """SQLite limite à 999 le nombre de valeurs d'une requête : une heure chargée doit passer."""
    conn = connexion(chemin_base)
    conn.executemany("INSERT INTO transactions (id, step, date_heure, type, montant, compte_emetteur, "
                     "compte_destinataire) VALUES (?, 402, '2026-01-17T17:00', 'TRANSFER', 10, 'A', 'B')",
                     [(1000 + i,) for i in range(2000)])
    conn.commit()
    nb, _ = analyser_step(conn, FauxMoteur(), 402)
    assert nb == 2000
