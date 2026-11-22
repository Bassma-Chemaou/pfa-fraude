"""
evaluation.py – Métriques et choix du seuil.

Cahier des charges §10.1 : métriques adaptées (precision, recall, F1).
Remarque (§8.2) : le score du modèle est un indicateur de risque entre 0 et 1.
Il sert à classer les transactions ; ce n'est pas une probabilité calibrée.
"""
import numpy as np
from sklearn.metrics import (average_precision_score, roc_auc_score, precision_score,
                             recall_score, f1_score, precision_recall_curve)


def evaluer(y, score, seuil=0.5):
    """Calcule les métriques pour un seuil donné."""
    pred = (score >= seuil).astype(int)
    return {
        "PR-AUC": average_precision_score(y, score),
        "ROC-AUC": roc_auc_score(y, score),
        "Precision": precision_score(y, pred, zero_division=0),
        "Rappel": recall_score(y, pred),
        "F1": f1_score(y, pred),
        "Fraudes manquees": int(((pred == 0) & (y == 1)).sum()),
        "Fausses alertes": int(((pred == 1) & (y == 0)).sum()),
        "Seuil": seuil,
    }


def choisir_seuil(y, score, rappel_min=0.95, plafond=0.5):
    """
    Seuil d'alerte : parmi les seuils qui détectent au moins `rappel_min` des fraudes,
    celui qui a la meilleure précision. Plafonné à 0,5 : on alerte même sans certitude.
    """
    p, r, s = precision_recall_curve(y, score)
    p, r = p[:-1], r[:-1]
    ok = np.where(r >= rappel_min)[0]
    meilleurs = ok[np.isclose(p[ok], p[ok].max())]
    i = meilleurs[np.argmax(r[meilleurs])]   # à précision égale, le plus grand rappel
    return min(float(s[i]), plafond)
