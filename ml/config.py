"""
config.py – Paramètres communs à tout le projet.
"""
from pathlib import Path

# Dossiers du projet
RACINE = Path(__file__).resolve().parent.parent
DOSSIER_DATA = RACINE / "data"
DOSSIER_RESULTATS = RACINE / "resultats"

# Fichier PaySim (à placer dans data/ si le téléchargement automatique échoue)
NOM_CSV = "paysim.csv"
CHEMIN_CSV = DOSSIER_DATA / NOM_CSV

# Colonnes attendues dans un fichier de transactions, avec leur type
TYPES_COLONNES = {
    "step": "int16",
    "type": "category",
    "amount": "float64",
    "nameOrig": "string",
    "oldbalanceOrg": "float64",
    "newbalanceOrig": "float64",
    "nameDest": "string",
    "oldbalanceDest": "float64",
    "newbalanceDest": "float64",
    "isFraud": "int8",
    "isFlaggedFraud": "int8",
}

# Types d'opérations autorisés
TYPES_OPERATIONS = {"CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER"}

# Graine aléatoire (résultats reproductibles)
GRAINE = 42
