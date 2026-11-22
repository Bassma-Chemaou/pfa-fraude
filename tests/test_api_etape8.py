"""
Tests de l'API de l'étape 8 : traitement d'une alerte par un analyste, partage en temps réel,
import réservé à l'administrateur.

Lancement : python -m pytest tests -v
"""
import importlib

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PFA_BASE", str(tmp_path / "test.db"))
    import backend.config, backend.base, backend.temps_reel, backend.api
    for m in (backend.config, backend.base, backend.temps_reel, backend.api):
        importlib.reload(m)
    from backend.base import connexion, creer_tables
    from backend.utilisateurs import creer_utilisateur
    from tests.test_traitement import FauxMoteur
    conn = connexion()
    creer_tables(conn)
    for nom, role in [("admin", "Administrateur"), ("ana", "Analyste"), ("sara", "Analyste")]:
        creer_utilisateur(conn, nom, nom.title(), "MotDePasse1", role)
    conn.execute("INSERT INTO transactions (id, step, date_heure, type, montant, compte_emetteur, compte_destinataire) "
                 "VALUES (3, 400, '2026-01-17T15:00', 'TRANSFER', 9000, 'C1', 'D1')")
    conn.execute("INSERT INTO comptes VALUES ('C1', 'Client C1', 'c1@x.test', '0')")
    conn.execute("INSERT INTO comptes VALUES ('D1', 'Client D1', 'd1@x.test', '0')")
    conn.commit(); conn.close()
    backend.api.simulation.fabrique_moteur = FauxMoteur
    with TestClient(backend.api.app) as c:
        h = entete(c, "admin")
        assert c.post("/api/simulation/preanalyser?jusqu_au_step=400", headers=h).status_code == 200
        yield c


def jeton(client, nom):
    return client.post("/api/auth/connexion", data={"username": nom, "password": "MotDePasse1"}).json()["access_token"]


def entete(client, nom):
    return {"Authorization": f"Bearer {jeton(client, nom)}"}


def test_analyste_traite_une_alerte(client):
    h = entete(client, "ana")
    a = client.get("/api/alertes", headers=h).json()["alertes"][0]
    r = client.post(f"/api/alertes/{a['id']}/statut", headers=h, json={"statut": "En cours d'analyse"})
    assert r.status_code == 200 and r.json()["assignee"] == "ana"
    r = client.post(f"/api/alertes/{a['id']}/statut", headers=h, json={"statut": "Rejetée"})
    assert r.status_code == 400                                     # commentaire obligatoire
    r = client.post(f"/api/alertes/{a['id']}/statut", headers=h,
                    json={"statut": "Rejetée", "commentaire": "Opération habituelle du client."})
    assert r.json()["statut"] == "Rejetée"


def test_partage_recu_en_temps_reel_puis_accuse(client):
    a = client.get("/api/alertes", headers=entete(client, "ana")).json()["alertes"][0]
    with client.websocket_connect(f"/ws?jeton={jeton(client, 'sara')}") as ws_sara:
        assert ws_sara.receive_json()["type"] == "bienvenue"
        r = client.post(f"/api/alertes/{a['id']}/partages", headers=entete(client, "ana"),
                        json={"destinataires": ["sara"], "type_fraude": "Compte mule"})
        assert r.status_code == 201
        message = ws_sara.receive_json()
        assert message["type"] == "partage" and message["partage"]["expediteur"] == "ana"
    p = client.post(f"/api/partages/{r.json()['id']}/accuse", headers=entete(client, "sara"),
                    json={"statut": "Reçu"}).json()
    assert p["destinataires"][0]["statut"] == "Reçu"


def test_consultation_transactions_graphe_temps(client):
    h = entete(client, "ana")
    assert client.get("/api/transactions?suspectes=true", headers=h).json()["total"] == 1
    assert client.get("/api/transactions/3", headers=h).json()["alertes"]
    assert len(client.get("/api/graphe/D1", headers=h).json()["noeuds"]) == 2
    assert client.get("/api/analyse-temporelle?granularite=jour", headers=h).status_code == 200
    assert client.get("/api/statistiques/tableau-de-bord", headers=h).json()["transactions_analysees"] == 1


def test_import_reserve_a_l_administrateur_et_fichier_incorrect_refuse(client):
    fichier = {"fichier": ("mauvais.csv", b"a,b\n1,2\n", "text/csv")}
    assert client.post("/api/imports", headers=entete(client, "ana"), files=fichier).status_code == 403
    r = client.post("/api/imports", headers=entete(client, "admin"), files=fichier)
    assert r.status_code == 400 and "manquantes" in r.json()["detail"]
    assert client.get("/api/statistiques/evaluation", headers=entete(client, "ana")).status_code == 403
