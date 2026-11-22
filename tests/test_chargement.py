"""
Tests du chargement (cahier des charges §10.2 :
« importer et consulter un fichier de transactions valide ; détecter un fichier incorrect »).

Lancement : python -m pytest tests -v
"""
import pandas as pd
import pytest

from ml.chargement import charger_transactions, verifier_qualite


def transactions_valides():
    return pd.DataFrame({
        "step": [1, 1, 2], "type": ["TRANSFER", "CASH_OUT", "PAYMENT"],
        "amount": [181.0, 181.0, 9839.64],
        "nameOrig": ["C1", "C2", "C3"], "oldbalanceOrg": [181.0, 181.0, 170136.0],
        "newbalanceOrig": [0.0, 0.0, 160296.36],
        "nameDest": ["C4", "C5", "M1"], "oldbalanceDest": [0.0, 21182.0, 0.0],
        "newbalanceDest": [0.0, 0.0, 0.0], "isFraud": [1, 1, 0], "isFlaggedFraud": [0, 0, 0],
    })


def test_fichier_valide(tmp_path):
    chemin = tmp_path / "ok.csv"
    transactions_valides().to_csv(chemin, index=False)
    df, rapport = charger_transactions(chemin)
    assert rapport["valide"]
    assert len(df) == 3
    assert "idTransaction" in df.columns


def test_colonne_manquante():
    df = transactions_valides().drop(columns=["amount"])
    assert not verifier_qualite(df)["valide"]


def test_type_inconnu():
    df = transactions_valides()
    df.loc[0, "type"] = "BITCOIN"
    assert not verifier_qualite(df)["valide"]


def test_montant_texte():
    df = transactions_valides()
    df["amount"] = ["abc", "10", "20"]
    assert not verifier_qualite(df)["valide"]


def test_montant_negatif():
    df = transactions_valides()
    df.loc[0, "amount"] = -50
    assert not verifier_qualite(df)["valide"]


def test_montant_nul_est_un_avertissement():
    df = transactions_valides()
    df.loc[0, "amount"] = 0
    rapport = verifier_qualite(df)
    assert rapport["valide"]
    assert any("montant nul" in a for a in rapport["avertissements"])


def test_fichier_illisible(tmp_path):
    chemin = tmp_path / "image.csv"
    chemin.write_bytes(b"\x89PNG\x00\x00\xff\xfe")
    with pytest.raises(ValueError):
        charger_transactions(chemin)
