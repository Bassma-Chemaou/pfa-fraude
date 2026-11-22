"""
chargement.py – Récupération, chargement et contrôle qualité des transactions.

Cahier des charges :
  §5.2  Importation des données (CSV) et vérification de la qualité
  §10.2 Importer un fichier valide ; détecter un fichier incorrect
"""
import shutil
from pathlib import Path

import pandas as pd

from ml.config import CHEMIN_CSV, DOSSIER_DATA, TYPES_COLONNES, TYPES_OPERATIONS


def telecharger_paysim():
    """Télécharge PaySim depuis Kaggle et le copie dans data/paysim.csv (une seule fois)."""
    if CHEMIN_CSV.exists():
        print(f"Dataset déjà présent : {CHEMIN_CSV}")
        return CHEMIN_CSV

    import kagglehub
    print("Téléchargement de PaySim depuis Kaggle (environ 180 Mo)...")
    dossier = kagglehub.dataset_download("ealaxi/paysim1")
    fichiers_csv = list(Path(dossier).glob("*.csv"))
    DOSSIER_DATA.mkdir(exist_ok=True)
    shutil.copy(fichiers_csv[0], CHEMIN_CSV)
    print(f"Copié dans : {CHEMIN_CSV}")
    return CHEMIN_CSV


def verifier_qualite(df):
    """
    Contrôle la qualité d'un fichier de transactions.
    Retourne un dictionnaire : {"valide": bool, "erreurs": [...], "avertissements": [...]}
      - erreur        : le fichier ne peut pas être utilisé
      - avertissement : le fichier est utilisable, mais certaines lignes posent problème
    """
    erreurs, avertissements = [], []

    # 1. Colonnes obligatoires
    manquantes = [c for c in TYPES_COLONNES if c not in df.columns]
    if manquantes:
        erreurs.append(f"Colonnes manquantes : {manquantes}")
        return {"valide": False, "erreurs": erreurs, "avertissements": avertissements}

    if len(df) == 0:
        erreurs.append("Le fichier ne contient aucune transaction.")
        return {"valide": False, "erreurs": erreurs, "avertissements": avertissements}

    # 2. Colonnes numériques vraiment numériques
    for col in ["step", "amount", "oldbalanceOrg", "newbalanceOrig",
                "oldbalanceDest", "newbalanceDest", "isFraud", "isFlaggedFraud"]:
        if not pd.api.types.is_numeric_dtype(df[col]):
            erreurs.append(f"La colonne '{col}' doit être numérique.")
    if erreurs:
        return {"valide": False, "erreurs": erreurs, "avertissements": avertissements}

    # 3. Valeurs manquantes
    nb_manquantes = int(df[list(TYPES_COLONNES)].isna().sum().sum())
    if nb_manquantes > 0:
        erreurs.append(f"{nb_manquantes} valeur(s) manquante(s).")

    # 4. Types d'opération inconnus
    inconnus = set(df["type"].astype(str).unique()) - TYPES_OPERATIONS
    if inconnus:
        erreurs.append(f"Types d'opération inconnus : {sorted(inconnus)}")

    # 5. Valeurs impossibles
    if (df["step"] < 1).any():
        erreurs.append("Des valeurs de 'step' sont inférieures à 1.")
    if not df["isFraud"].isin([0, 1]).all():
        erreurs.append("'isFraud' doit valoir 0 ou 1.")
    if (df["amount"] < 0).any():
        erreurs.append("Des montants sont négatifs.")

    # 6. Avertissements (lignes utilisables mais suspectes)
    nb_doublons = int(df.duplicated().sum())
    if nb_doublons > 0:
        avertissements.append(f"{nb_doublons} ligne(s) dupliquée(s).")
    nb_montant_nul = int((df["amount"] == 0).sum())
    if nb_montant_nul > 0:
        avertissements.append(f"{nb_montant_nul} transaction(s) de montant nul.")

    return {"valide": len(erreurs) == 0, "erreurs": erreurs, "avertissements": avertissements}


def charger_transactions(chemin=CHEMIN_CSV):
    """Charge un CSV de transactions, vérifie sa qualité et ajoute un identifiant de transaction."""
    try:
        df = pd.read_csv(chemin)
    except Exception as e:
        raise ValueError(f"Fichier illisible ou au mauvais format : {e}")

    rapport = verifier_qualite(df)
    if not rapport["valide"]:
        raise ValueError("Fichier incorrect :\n- " + "\n- ".join(rapport["erreurs"]))

    df = df.astype(TYPES_COLONNES)                 # types compacts : moins de mémoire
    df.insert(0, "idTransaction", range(len(df)))  # identifiant unique de transaction
    return df, rapport
