"""
outils.py – Petites fonctions communes à la plateforme.
"""
import json
from datetime import timedelta

from backend.config import DEBUT_SIMULATION

RANG_NIVEAU = {"Faible": 0, "Modéré": 1, "Élevé": 2}


def date_heure(step):
    """Convertit un step PaySim (1 step = 1 heure) en date et heure lisibles."""
    return (DEBUT_SIMULATION + timedelta(hours=int(step) - 1)).isoformat(timespec="minutes")


def ligne_json(ligne, *colonnes_json):
    """Convertit une ligne SQLite en dictionnaire et décode les colonnes stockées en JSON."""
    d = dict(ligne)
    for c in colonnes_json:
        if d.get(c) is not None:
            d[c] = json.loads(d[c])
    return d


def pagination(page, taille, maximum=200):
    taille = max(1, min(int(taille), maximum))
    page = max(1, int(page))
    return taille, (page - 1) * taille
