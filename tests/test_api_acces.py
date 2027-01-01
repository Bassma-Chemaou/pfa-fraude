"""
Tests de l'API : authentification et contrôle des accès selon le profil.
Cahier des charges §10.2 « vérifier le contrôle d'accès selon le profil » et scénario 8.

Lancement : python -m pytest tests -v
"""
import importlib

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402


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
    creer_utilisateur(conn, "admin", "Admin", "Admin2026!", "Administrateur")
    creer_utilisateur(conn, "analyste", "Analyste", "Analyste2026!", "Analyste")
    conn.close()
    with TestClient(backend.api.app) as c:
        yield c


def jeton(client, nom, mdp):
    r = client.post("/api/auth/connexion", data={"username": nom, "password": mdp})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_connexion_refusee_avec_mauvais_mot_de_passe(client):
    r = client.post("/api/auth/connexion", data={"username": "admin", "password": "faux"})
    assert r.status_code == 401


def test_acces_sans_connexion_refuse(client):
    assert client.get("/api/statistiques/resume").status_code == 401


def test_les_deux_profils_accedent_au_resume(client):
    for nom, mdp in [("admin", "Admin2026!"), ("analyste", "Analyste2026!")]:
        assert client.get("/api/statistiques/resume", headers=jeton(client, nom, mdp)).status_code == 200


def test_analyste_ne_peut_pas_gerer_les_utilisateurs(client):
    h = jeton(client, "analyste", "Analyste2026!")
    assert client.get("/api/utilisateurs", headers=h).status_code == 403
    r = client.post("/api/utilisateurs", headers=h, json={"nom_utilisateur": "pirate", "nom_complet": "P",
                                                          "mot_de_passe": "12345678", "role": "Administrateur"})
    assert r.status_code == 403
    assert client.get("/api/journal", headers=h).status_code == 403


def test_refus_d_acces_journalise(client):
    client.get("/api/utilisateurs", headers=jeton(client, "analyste", "Analyste2026!"))
    journal = client.get("/api/journal", headers=jeton(client, "admin", "Admin2026!")).json()
    assert any(l["action"] == "Accès refusé" for l in journal)


def test_admin_cree_un_utilisateur(client):
    h = jeton(client, "admin", "Admin2026!")
    r = client.post("/api/utilisateurs", headers=h, json={"nom_utilisateur": "sara", "nom_complet": "Sara",
                                                          "mot_de_passe": "Sara2026!", "role": "Analyste"})
    assert r.status_code == 201 and "mot_de_passe" not in r.json()
    assert jeton(client, "sara", "Sara2026!")


def test_erreur_metier_renvoie_400(client):
    h = jeton(client, "admin", "Admin2026!")
    r = client.put("/api/parametres/vitesse_simulation", headers=h, json={"valeur": "rapide"})
    assert r.status_code == 400
