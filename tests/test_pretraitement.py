"""
Tests du prétraitement (cahier des charges §11.4 : chronologie et absence de fuite).

Lancement : python -m pytest tests -v
"""
import numpy as np
import pandas as pd

from ml.pretraitement import (preparer, decouper_chronologiquement,
                              variables_reference, sous_echantillonner)


def jeu_de_test(n=2000, graine=0):
    rng = np.random.default_rng(graine)
    types = rng.choice(["TRANSFER", "CASH_OUT", "PAYMENT", "CASH_IN"], n)
    montant = rng.uniform(1, 1000, n).round(2)
    montant[:5] = 0                                   # 5 montants nuls
    return pd.DataFrame({
        "idTransaction": np.arange(n),
        "step": np.sort(rng.integers(1, 100, n))[::-1],   # volontairement dans le désordre
        "type": types, "amount": montant,
        "nameOrig": [f"C{i}" for i in range(n)], "oldbalanceOrg": montant,
        "newbalanceOrig": 0.0, "nameDest": [f"C{i % 50}" for i in range(n)],
        "oldbalanceDest": 0.0, "newbalanceDest": montant,
        "isFraud": (rng.random(n) < 0.05).astype(int), "isFlaggedFraud": 0,
    })


def test_preparer_garde_transfer_cashout_et_supprime_montants_nuls():
    d, infos = preparer(jeu_de_test())
    assert set(d["type"]) <= {"TRANSFER", "CASH_OUT"}
    assert (d["amount"] > 0).all()
    assert infos["lignes_finales"] == len(d)


def test_preparer_trie_chronologiquement():
    d, _ = preparer(jeu_de_test())
    assert d["step"].is_monotonic_increasing


def test_decoupage_respecte_le_temps():
    d, _ = preparer(jeu_de_test())
    d, fin_train, fin_val = decouper_chronologiquement(d)
    train, val, test = (d[d.ensemble == e] for e in ["train", "validation", "test"])
    # le passé avant le futur, sans step partagé
    assert train.step.max() < val.step.min()
    assert val.step.max() < test.step.min()
    assert train.step.max() == fin_train and val.step.max() == fin_val


def test_variables_reference():
    d, _ = preparer(jeu_de_test())
    X = variables_reference(d)
    assert X.shape[1] == 10
    assert not X.isna().any().any()
    assert (X["compte_vide"] == 1).all()     # dans ce jeu, montant = solde de l'émetteur


def test_sous_echantillonnage_garde_toutes_les_fraudes():
    d, _ = preparer(jeu_de_test())
    X, y = variables_reference(d), d["isFraud"].values
    Xs, ys = sous_echantillonner(X, y, ratio_normales=3)
    assert ys.sum() == y.sum()
    assert (ys == 0).sum() <= 3 * y.sum()
