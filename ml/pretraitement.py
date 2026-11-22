"""
pretraitement.py – Préparation des données pour la modélisation.

Cahier des charges :
  §5.2  Préparation des données
  §11.4 Séparation des données, conservation de la chronologie, pas de fuite d'information
"""
import numpy as np
import pandas as pd

TYPES_MODELE = ["TRANSFER", "CASH_OUT"]   # les seuls types contenant des fraudes (étape 1)


def preparer(df):
    """
    1. garde TRANSFER et CASH_OUT
    2. supprime les transactions de montant nul (aucun argent ne circule)
    3. trie dans l'ordre chronologique (step, puis ordre du fichier)
    Retourne (df_prepare, infos) où infos résume ce qui a été fait.
    """
    infos = {"lignes_depart": len(df)}

    d = df[df["type"].isin(TYPES_MODELE)].copy()
    d["type"] = d["type"].astype(str)
    infos["apres_filtrage_types"] = len(d)

    infos["montants_nuls_supprimes"] = int((d["amount"] == 0).sum())
    d = d[d["amount"] > 0]

    d = d.sort_values(["step", "idTransaction"], kind="stable").reset_index(drop=True)
    infos["lignes_finales"] = len(d)
    infos["fraudes"] = int(d["isFraud"].sum())
    return d, infos


def decouper_chronologiquement(d, part_train=0.70, part_val=0.15):
    """
    Sépare les données en train / validation / test DANS L'ORDRE DU TEMPS.
    Les coupures tombent entre deux steps : une même heure n'est jamais dans deux ensembles.
    Ajoute une colonne 'ensemble' et retourne (d, step_fin_train, step_fin_val).
    """
    cumul = d.groupby("step").size().cumsum() / len(d)
    step_fin_train = int(cumul[cumul <= part_train].index.max())
    step_fin_val = int(cumul[cumul <= part_train + part_val].index.max())

    d["ensemble"] = np.where(d["step"] <= step_fin_train, "train",
                    np.where(d["step"] <= step_fin_val, "validation", "test"))
    return d, step_fin_train, step_fin_val


def variables_reference(d):
    """
    Variables du modèle de référence : uniquement la transaction elle-même
    (ni historique, ni graphe). Les montants sont passés au logarithme.
    """
    X = pd.DataFrame(index=d.index)
    X["est_transfert"] = (d["type"] == "TRANSFER").astype("int8")
    for col in ["amount", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest"]:
        X["log_" + col] = np.log1p(d[col])
    X["erreurSoldeOrig"] = d["newbalanceOrig"] + d["amount"] - d["oldbalanceOrg"]
    X["erreurSoldeDest"] = d["oldbalanceDest"] + d["amount"] - d["newbalanceDest"]
    X["compte_vide"] = np.isclose(d["amount"], d["oldbalanceOrg"]).astype("int8")
    X["dest_soldes_nuls"] = ((d["oldbalanceDest"] == 0) & (d["newbalanceDest"] == 0)).astype("int8")
    return X.astype("float32")


def sous_echantillonner(X, y, ratio_normales=10, graine=42):
    """
    Garde toutes les fraudes et un échantillon de transactions normales
    (ratio_normales normales pour 1 fraude). À appliquer UNIQUEMENT sur l'entraînement.
    """
    rng = np.random.default_rng(graine)
    pos = np.where(y == 1)[0]
    neg = np.where(y == 0)[0]
    neg_garde = rng.choice(neg, size=min(len(neg), len(pos) * ratio_normales), replace=False)
    sel = np.sort(np.concatenate([pos, neg_garde]))
    return X.iloc[sel], y[sel]
