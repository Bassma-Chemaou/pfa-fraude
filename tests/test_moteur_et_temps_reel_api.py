"""
Tests du moteur de détection (vrai XGBoost, petit modèle) et de l'API temps réel.
Cahier des charges : F3, F4, F6, scénarios 2, 5 et 8.

Lancement : python -m pytest tests -v
"""
import importlib
import json

import numpy as np
import pandas as pd
import pytest

from ml.explication import VARIABLES_FINALES


# ---------------------------------------------------------------------------
# Moteur de détection
# ---------------------------------------------------------------------------
@pytest.fixture
def petit_moteur(tmp_path):
    xgb = pytest.importorskip("xgboost")
    import joblib
    from backend.moteur import MoteurDetection

    rng = np.random.default_rng(0)
    n = 400
    d = pd.DataFrame({v: rng.random(n) for v in VARIABLES_FINALES if v not in ("est_transfert", "log_amount")})
    d["idTransaction"] = np.arange(n)
    d["ensemble"] = "test"
    d["type"] = rng.choice(["TRANSFER", "CASH_OUT"], n)
    d["amount"] = rng.uniform(100, 1e6, n)
    y = (d["nb_transferts_meme_montant"] > 0.8).astype(int)          # règle simple à apprendre
    d.to_parquet(tmp_path / "variables.parquet")
    X = d.assign(est_transfert=(d.type == "TRANSFER").astype(int), log_amount=np.log1p(d.amount))[VARIABLES_FINALES]
    modele = xgb.XGBClassifier(n_estimators=20, max_depth=3).fit(X, y)
    joblib.dump(modele, tmp_path / "modele_final.joblib")
    (tmp_path / "config_modele.json").write_text(json.dumps({"variables": VARIABLES_FINALES}))
    return MoteurDetection(tmp_path, tmp_path / "variables.parquet"), d


def test_moteur_donne_un_resultat_pour_chaque_transaction(petit_moteur):
    moteur, d = petit_moteur
    res = moteur.analyser([0, 1, 2, 999999], 0.5, 0.9)
    assert set(res) == {0, 1, 2, 999999}
    assert all(0 <= r["score"] <= 1 for r in res.values())


def test_type_hors_perimetre(petit_moteur):
    moteur, _ = petit_moteur
    r = moteur.analyser([999999], 0.5, 0.9)[999999]          # transaction inconnue du modèle (ex. PAYMENT)
    assert r["niveau"] == "Faible" and r["version"].startswith("Hors périmètre")


def test_motifs_seulement_pour_les_transactions_suspectes(petit_moteur):
    moteur, d = petit_moteur
    res = moteur.analyser(list(d["idTransaction"]), 0.5, 0.9)
    for r in res.values():
        assert (r["motifs"] is not None) == (r["statut"] == "Suspecte")
    suspects = [r for r in res.values() if r["statut"] == "Suspecte"]
    assert suspects and any("transfert du même montant" in m["texte"] for r in suspects for m in r["motifs"])


def test_resultats_du_moteur_ecrivables_en_json(petit_moteur):
    """Les nombres numpy (float32) de XGBoost doivent être convertis : sinon l'alerte ne peut pas être enregistrée."""
    moteur, d = petit_moteur
    res = moteur.analyser(list(d["idTransaction"]), 0.5, 0.9)
    json.dumps(res, ensure_ascii=False)


# ---------------------------------------------------------------------------
# API temps réel
# ---------------------------------------------------------------------------
@pytest.fixture
def client(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    monkeypatch.setenv("PFA_BASE", str(tmp_path / "test.db"))
    import backend.config, backend.base, backend.temps_reel, backend.api
    for m in (backend.config, backend.base, backend.temps_reel, backend.api):
        importlib.reload(m)
    from backend.base import connexion, creer_tables
    from backend.utilisateurs import creer_utilisateur
    from tests.test_traitement import FauxMoteur
    conn = connexion()
    creer_tables(conn)
    creer_utilisateur(conn, "admin", "Admin", "Admin2026!", "Administrateur")
    creer_utilisateur(conn, "analyste", "Analyste", "Analyste2026!", "Analyste")
    for i, step in [(2, 400), (3, 401)]:
        conn.execute("INSERT INTO transactions (id, step, date_heure, type, montant, compte_emetteur, compte_destinataire) "
                     "VALUES (?, ?, '2026-01-17T15:00', 'TRANSFER', 1000, 'C1', 'D1')", (i, step))
    conn.commit(); conn.close()
    backend.api.simulation.fabrique_moteur = FauxMoteur
    with TestClient(backend.api.app) as c:
        yield c


def jeton(client, nom, mdp):
    return client.post("/api/auth/connexion", data={"username": nom, "password": mdp}).json()["access_token"]


def test_seul_l_administrateur_pilote_la_simulation(client):
    h = {"Authorization": f"Bearer {jeton(client, 'analyste', 'Analyste2026!')}"}
    assert client.post("/api/simulation/demarrer", headers=h).status_code == 403
    assert client.post("/api/simulation/preanalyser?jusqu_au_step=400", headers=h).status_code == 403
    assert client.get("/api/simulation/etat", headers=h).status_code == 200


def test_preanalyse_cree_des_alertes_visibles(client):
    h = {"Authorization": f"Bearer {jeton(client, 'admin', 'Admin2026!')}"}
    r = client.post("/api/simulation/preanalyser?jusqu_au_step=401", headers=h).json()
    assert r["transactions_analysees"] == 2 and r["alertes_creees"] == 2
    alertes = client.get("/api/alertes", headers=h).json()
    assert alertes["total"] == 2 and alertes["alertes"][0]["statut"] == "Nouvelle"
    assert client.get("/api/simulation/etat", headers=h).json()["prochain_step"] is None


def test_websocket_refuse_sans_jeton(client):
    from starlette.websockets import WebSocketDisconnect
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws") as ws:
            ws.receive_json()


def test_websocket_accepte_avec_jeton(client):
    with client.websocket_connect(f"/ws?jeton={jeton(client, 'analyste', 'Analyste2026!')}") as ws:
        assert ws.receive_json() == {"type": "bienvenue", "utilisateur": "analyste"}
