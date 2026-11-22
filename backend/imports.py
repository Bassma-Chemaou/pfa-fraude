"""
imports.py – Import d'un fichier de transactions (CSV) depuis la plateforme.

Cahier des charges :
  §5.1 / §5.2  l'administrateur importe des fichiers de transactions ; la qualité est vérifiée
  scénario 1   le fichier est importé, vérifié et préparé pour l'analyse
  §10.2        détecter un fichier incorrect (il est refusé et le refus est enregistré)

Fonctionnement :
  1. contrôle qualité (le même que pour PaySim : ml/chargement.py) -> refus si erreur
  2. les transactions reçoivent de nouveaux identifiants et sont enregistrées « à analyser »
  3. les variables temporelles et de graphe sont calculées avec ml/variables.py
     (sur l'historique contenu dans le fichier importé) et stockées pour le moteur
  4. la simulation (ou la pré-analyse) les analyse comme les autres transactions
"""
import io
import json

import numpy as np
import pandas as pd

from backend.base import journaliser, maintenant
from backend.charger_donnees import coordonnees_fictives
from backend.outils import date_heure
from backend.utilisateurs import ErreurMetier
from ml.chargement import charger_transactions
from ml.explication import VARIABLES_FINALES
from ml.variables import calculer_variables


def _enregistrer_import(conn, utilisateur, nom_fichier, nb_lignes, statut, messages):
    cur = conn.execute("INSERT INTO imports (utilisateur, nom_fichier, nb_lignes, statut, messages, date) "
                       "VALUES (?, ?, ?, ?, ?, ?)",
                       (utilisateur, nom_fichier, nb_lignes, statut, json.dumps(messages, ensure_ascii=False),
                        maintenant()))
    conn.commit()
    return cur.lastrowid


def importer_csv(conn, contenu, nom_fichier, utilisateur):
    # 1. Contrôle qualité
    try:
        df, rapport = charger_transactions(io.BytesIO(contenu))
    except ValueError as e:
        _enregistrer_import(conn, utilisateur, nom_fichier, 0, "Refusé", [str(e)])
        journaliser(conn, utilisateur, "Import refusé", {"fichier": nom_fichier})
        raise ErreurMetier(str(e))

    # 2. Nouveaux identifiants (à la suite des transactions existantes)
    premier_id = (conn.execute("SELECT COALESCE(MAX(id), -1) FROM transactions").fetchone()[0]) + 1
    df["idTransaction"] = np.arange(premier_id, premier_id + len(df))
    id_import = _enregistrer_import(conn, utilisateur, nom_fichier, len(df), "Accepté", rapport["avertissements"])

    conn.executemany(
        "INSERT INTO transactions (id, step, date_heure, type, montant, compte_emetteur, compte_destinataire, "
        "solde_avant_emetteur, solde_apres_emetteur, solde_avant_dest, solde_apres_dest, fraude_reelle, id_import) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        [(int(r.idTransaction), int(r.step), date_heure(r.step), str(r.type), float(r.amount), r.nameOrig,
          r.nameDest, float(r.oldbalanceOrg), float(r.newbalanceOrig), float(r.oldbalanceDest),
          float(r.newbalanceDest), int(r.isFraud), id_import) for r in df.itertuples(index=False)])
    comptes = pd.unique(pd.concat([df["nameOrig"], df["nameDest"]]).astype(str))
    conn.executemany("INSERT OR IGNORE INTO comptes VALUES (?, ?, ?, ?)",
                     [(c, *coordonnees_fictives(c)) for c in comptes])

    # 3. Variables pour le moteur (seulement TRANSFER et CASH_OUT, comme à l'entraînement)
    v = calculer_variables(df)
    v = v[v["type"].isin(["TRANSFER", "CASH_OUT"]) & (v["amount"] > 0)]
    lignes = []
    for r in v[["idTransaction", "amount"] + VARIABLES_FINALES].itertuples(index=False):
        valeurs = {k: (None if pd.isna(x) else float(x)) for k, x in zip(["amount"] + VARIABLES_FINALES, r[1:])}
        lignes.append((int(r[0]), json.dumps(valeurs)))
    conn.executemany("INSERT INTO variables_transactions VALUES (?, ?)", lignes)
    conn.commit()
    journaliser(conn, utilisateur, "Import accepté",
                {"fichier": nom_fichier, "transactions": len(df), "id_import": id_import})
    return {"id_import": id_import, "statut": "Accepté", "transactions": len(df),
            "transactions_notees_par_le_modele": len(lignes), "comptes": len(comptes),
            "avertissements": rapport["avertissements"],
            "steps": [int(df["step"].min()), int(df["step"].max())]}
