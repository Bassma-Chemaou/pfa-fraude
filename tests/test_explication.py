"""
Tests des niveaux de risque et des explications (cahier des charges §8.3, §8.4, F6).

Lancement : python -m pytest tests -v
"""
import math

from ml.explication import niveau_risque, expliquer, VARIABLES_FINALES


def test_niveaux_de_risque():
    assert niveau_risque(0.10, 0.46, 0.99) == ("Faible", "Normale")
    assert niveau_risque(0.60, 0.46, 0.99) == ("Modéré", "Suspecte")
    assert niveau_risque(0.995, 0.46, 0.99) == ("Élevé", "Suspecte")


def test_le_modele_ne_confirme_jamais_une_fraude():
    for score in [0.0, 0.5, 1.0]:
        assert niveau_risque(score, 0.46, 0.99)[1] != "Fraude"


def transaction(nouveau_destinataire):
    valeurs = {v: 1.0 for v in VARIABLES_FINALES}
    valeurs.update({"heure": 3, "est_nuit": 1, "nb_transferts_meme_montant": 1})
    if nouveau_destinataire:
        valeurs.update({"dest_nb_recus_avant": 0, "dest_nouveau": 1, "pagerank_dest_relatif": 1.0,
                        "dest_temps_depuis_dernier": math.nan, "ratio_montant_moy_dest": math.nan})
    contributions = {v: 0.5 for v in VARIABLES_FINALES}
    contributions["log_amount"] = -0.3                      # pousse vers « normale »
    return valeurs, contributions


def test_explication_en_pourcentages():
    motifs = expliquer(*transaction(False), montant=250000.0, top=20)
    assert motifs and all(m["poids_pct"] > 0 for m in motifs)
    assert abs(sum(m["poids_pct"] for m in motifs) - 100) < 0.5
    assert not any("Montant de l'opération" in m["texte"] for m in motifs)   # contribution négative exclue


def test_pas_de_phrases_en_double_pour_un_nouveau_destinataire():
    motifs = expliquer(*transaction(True), montant=250000.0, top=20)
    textes = [m["texte"] for m in motifs]
    assert len(textes) == len(set(textes))
    assert sum("Destinataire jamais vu" in t for t in textes) == 1
    assert not any("Première réception" in t and "jamais vu" not in t for t in textes)


def test_explication_avec_des_nombres_numpy_est_ecrivable_en_json():
    import json
    import numpy as np
    valeurs, contributions = transaction(False)
    contributions = {k: np.float32(v) for k, v in contributions.items()}
    json.dumps(expliquer(valeurs, contributions, montant=1000.0))
