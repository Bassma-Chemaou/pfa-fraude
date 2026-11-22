"""
Tests des variables temporelles et de graphe.

Cahier des charges §10.3 : « une prédiction à un instant donné ne devra pas
utiliser des transactions futures ». On recalcule chaque variable avec une méthode
simple (boucle sur les transactions PASSÉES uniquement) et on compare.

Lancement : python -m pytest tests -v
"""
import numpy as np
import pandas as pd
import pytest

from ml.variables import calculer_variables


@pytest.fixture(scope="module")
def donnees():
    rng = np.random.default_rng(1)
    n = 3000
    df = pd.DataFrame({
        "idTransaction": np.arange(n),
        "step": rng.integers(1, 120, n),
        "type": rng.choice(["TRANSFER", "CASH_OUT", "PAYMENT", "CASH_IN"], n),
        "amount": rng.choice([100.0, 250.0, 999.0, 5000.0], n),   # montants répétés -> motif testé
        "nameOrig": [f"C{i}" for i in rng.integers(0, 600, n)],  # comptes récurrents -> graphe testé
        "oldbalanceOrg": 0.0, "newbalanceOrig": 0.0,
        "nameDest": [f"C{i}" for i in rng.integers(0, 600, n)],
        "oldbalanceDest": 0.0, "newbalanceDest": 0.0,
        "isFraud": (rng.random(n) < 0.1).astype(int), "isFlaggedFraud": 0,
    })
    return calculer_variables(df)


def test_resultat_trie_chronologiquement(donnees):
    assert donnees["step"].is_monotonic_increasing


def test_aucune_valeur_infinie(donnees):
    num = donnees.select_dtypes("number")
    assert not np.isinf(num.values).any()


def test_variables_utilisent_seulement_le_passe(donnees):
    df = donnees
    rng = np.random.default_rng(2)
    for i in rng.choice(len(df), 200, replace=False):
        t = df.iloc[i]
        passe = df[df["ordre"] < t["ordre"]]                  # transactions AVANT celle-ci
        recues = passe[passe["code_dest"] == t["code_dest"]]
        attendu = {
            "dest_nb_recus_avant": len(recues),
            "dest_nb_recus_1h": (recues["step"] >= t["step"] - 1).sum(),
            "dest_nb_recus_24h": (recues["step"] >= t["step"] - 24).sum(),
            "dest_fraudes_connues": recues.loc[recues["step"] <= t["step"] - 24, "isFraud"].sum(),
            "dest_nb_envois_avant": (passe["code_orig"] == t["code_dest"]).sum(),
            "orig_nb_envois_avant": (passe["code_orig"] == t["code_orig"]).sum(),
            "orig_nb_recus_avant": (passe["code_dest"] == t["code_orig"]).sum(),
            "nb_transferts_meme_montant": ((passe["step"] == t["step"])
                                           & (passe["amount"] == t["amount"])
                                           & (passe["type"] == "TRANSFER")).sum(),
        }
        if len(recues):
            attendu["dest_temps_depuis_dernier"] = t["step"] - recues["step"].iloc[-1]
            attendu["ratio_montant_moy_dest"] = t["amount"] / recues["amount"].mean()
        for var, valeur in attendu.items():
            assert np.isclose(t[var], valeur), f"{var} incorrect pour la ligne {i}"


def test_pagerank_destinataire_nouveau_vaut_1(donnees):
    nouveaux = donnees[donnees["dest_nouveau"] == 1]
    assert np.allclose(nouveaux["pagerank_dest_relatif"], 1.0)
