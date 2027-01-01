"""
Tests de la version en ligne : base de démonstration (backend/exporter_demo.py) et moteur
précalculé (les résultats du vrai modèle, relus sans XGBoost). Le vrai modèle est remplacé par un faux.
"""
import json
import sys
import types

import pytest

from backend.base import connexion, creer_tables
from backend.utilisateurs import creer_utilisateur


class FauxModele:
    """Se comporte comme backend.moteur.MoteurDetection : score élevé pour les fraudes PaySim."""
    def __init__(self):
        self.conn = None

    def analyser(self, ids, seuil_alerte, seuil_eleve, variables_supplementaires=None):
        from backend.config import CHEMIN_BASE
        conn = connexion(CHEMIN_BASE)
        fraude = {r[0]: r[1] for r in conn.execute("SELECT id, fraude_reelle FROM transactions")}
        conn.close()
        res = {}
        for i in ids:
            s = 0.999 if fraude.get(i) else 0.01
            res[i] = {"score": s, "niveau": "x", "statut": "x", "version": "vrai modèle",
                      "motifs": [{"texte": "Motif", "groupe": "Temporel", "poids_pct": 100.0}] if s >= seuil_alerte else None}
        return res


@pytest.fixture
def base_complete(tmp_path, monkeypatch):
    chemin = tmp_path / "plateforme.db"
    for module in ("backend.config", "backend.exporter_demo", "backend.base", "backend.migrer_v2"):
        monkeypatch.setattr(f"{module}.CHEMIN_BASE", chemin, raising=False)
    monkeypatch.setattr("backend.exporter_demo.SORTIE", tmp_path / "demo.db")
    conn = connexion(chemin)
    creer_tables(conn)
    # comme dans la vraie base : les transactions viennent d'un import (id_import renseigné)
    conn.execute("INSERT INTO imports (id, utilisateur, nom_fichier, nb_lignes, statut, date) VALUES (1, 'système', 'paysim.csv', 6, 'Accepté', 'x')")
    for i, step in enumerate([377, 377, 378, 379, 380, 500], start=1):
        conn.execute("INSERT INTO transactions (id, step, date_heure, type, montant, compte_emetteur, compte_destinataire, "
                     "fraude_reelle, traitee, id_import) VALUES (?, ?, '2026-01-16T16:00', 'TRANSFER', 1000, ?, 'D', ?, 1, 1)",
                     (i, step, f"C{i}", int(i in (2, 4))))
        conn.execute("INSERT INTO comptes VALUES (?, ?, NULL, NULL)", (f"C{i}", f"Client C{i}"))
    conn.execute("INSERT INTO comptes VALUES ('D', 'Client D', NULL, NULL)")
    conn.commit()
    creer_utilisateur(conn, "admin", "Admin", "Admin2026!", "Administrateur")
    conn.close()
    monkeypatch.setitem(sys.modules, "backend.moteur", types.SimpleNamespace(MoteurDetection=FauxModele))
    return tmp_path


def test_base_de_demo_autonome(base_complete, monkeypatch):
    import backend.exporter_demo as ex
    monkeypatch.setattr(sys, "argv", ["exporter_demo", "--heures", "3", "--preanalyse", "2"])
    ex.main()
    demo = connexion(base_complete / "demo.db")
    assert demo.execute("SELECT COUNT(*) FROM transactions").fetchone()[0] == 4          # heures 377 à 379
    assert demo.execute("SELECT COUNT(*) FROM predictions_precalculees").fetchone()[0] == 4
    assert demo.execute("SELECT COUNT(*) FROM transactions WHERE traitee = 1").fetchone()[0] == 3   # 2 heures pré-analysées
    assert demo.execute("SELECT COUNT(*) FROM alertes").fetchone()[0] == 1              # la fraude de l'heure 377
    roles = {r[0] for r in demo.execute("SELECT role FROM utilisateurs")}
    assert {"Administrateur", "Expert technique", "Client"} <= roles


def test_moteur_precalcule_applique_les_seuils_actuels(tmp_path, monkeypatch):
    chemin = tmp_path / "demo.db"
    conn = connexion(chemin)
    creer_tables(conn)
    conn.executemany("INSERT INTO predictions_precalculees VALUES (?, ?, ?, 'v')",
                     [(1, 0.10, json.dumps([{"texte": "m", "groupe": "Temporel", "poids_pct": 100}])), (2, 0.999, "[]")])
    conn.commit(); conn.close()
    import backend.moteur_precalcule as mp
    monkeypatch.setattr(mp, "connexion", lambda: connexion(chemin))
    m = mp.MoteurPrecalcule()
    r = m.analyser([1, 2, 3], 0.2793, 0.995)
    assert (r[1]["niveau"], r[1]["motifs"]) == ("Faible", None)
    assert r[2]["niveau"] == "Élevé"
    assert r[3]["version"] == "Hors périmètre du modèle"                               # transaction inconnue
    r = m.analyser([1], 0.05, 0.995)                                                     # l'Expert baisse le seuil
    assert r[1]["niveau"] == "Modéré" and r[1]["motifs"][0]["texte"] == "m"
