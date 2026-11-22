"""
moteur.py – Moteur de détection utilisé par la plateforme (le modèle final, sans réentraînement).

Cahier des charges :
  F3 / F4  prédiction et indicateur de risque pour chaque transaction
  F6       principaux motifs de signalement (SHAP)
  §11.3    le modèle entraîné est chargé et exploité depuis l'application

Variables : elles ont été calculées par ml/variables.py en n'utilisant QUE les transactions
passées (vérifié par tests/test_variables.py). Les relire ici donne donc exactement ce
qu'un calcul « au fil de l'eau » produirait au moment de chaque transaction.
"""
import json

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb

from backend.config import DOSSIER_MODELE, FICHIER_VARIABLES
from ml.explication import expliquer, niveau_risque

HORS_PERIMETRE = "Hors périmètre du modèle"


class MoteurDetection:
    def __init__(self, dossier_modele=DOSSIER_MODELE, fichier_variables=FICHIER_VARIABLES):
        self.modele = joblib.load(dossier_modele / "modele_final.joblib")
        config = json.loads((dossier_modele / "config_modele.json").read_text(encoding="utf-8"))
        self.variables = config["variables"]
        self.version = "XGBoost – modèle final (13 variables)"

        calculees = [v for v in self.variables if v not in ("est_transfert", "log_amount")]
        d = pd.read_parquet(fichier_variables, columns=["idTransaction", "ensemble", "type", "amount"] + calculees)
        d = d[d["ensemble"] == "test"]
        d["est_transfert"] = (d["type"] == "TRANSFER").astype("int8")
        d["log_amount"] = np.log1p(d["amount"])
        self.X = d.set_index("idTransaction")[self.variables].astype("float32")
        self.montants = d.set_index("idTransaction")["amount"]

    def analyser(self, ids, seuil_alerte, seuil_eleve, variables_supplementaires=None):
        """
        Analyse une liste de transactions. Renvoie {id: {score, niveau, statut, motifs, version}}.
        - transactions de PaySim : variables lues dans le fichier de l'étape 3
        - transactions importées : variables fournies dans `variables_supplementaires`
          ({id: {variable: valeur, ..., "amount": montant}}), calculées à l'import
        Les types sans aucune fraude observée (CASH_IN, PAYMENT, DEBIT) ne sont pas notés par le
        modèle : ils reçoivent un niveau Faible et la mention « hors périmètre ».
        """
        supp = variables_supplementaires or {}
        connus = self.X.index.intersection(pd.Index(ids))
        X, montants = self.X.loc[connus], self.montants.loc[connus]
        autres = [i for i in ids if i in supp and i not in set(connus)]
        if autres:
            Xa = pd.DataFrame([supp[i] for i in autres], index=pd.Index(autres, name="idTransaction"))
            X = pd.concat([X, Xa[self.variables].astype("float32")])
            montants = pd.concat([montants, Xa["amount"].astype(float)])

        resultats = {}
        if len(X):
            scores = self.modele.predict_proba(X)[:, 1]
            suspects = np.where(scores >= seuil_alerte)[0]
            contributions = {}
            if len(suspects):
                c = self.modele.get_booster().predict(xgb.DMatrix(X.iloc[suspects]), pred_contribs=True)
                contributions = {int(suspects[k]): c[k, :-1].astype(float) for k in range(len(suspects))}
            for k, id_tx in enumerate(X.index):
                niveau, statut = niveau_risque(float(scores[k]), seuil_alerte, seuil_eleve)
                motifs = None
                if k in contributions:
                    motifs = expliquer(X.iloc[k].astype(float).to_dict(),
                                       dict(zip(self.variables, contributions[k].tolist())),
                                       float(montants[id_tx]))
                resultats[int(id_tx)] = {"score": float(scores[k]), "niveau": niveau, "statut": statut,
                                         "motifs": motifs, "version": self.version}
        for id_tx in ids:
            resultats.setdefault(int(id_tx), {"score": 0.0, "niveau": "Faible", "statut": "Normale",
                                              "motifs": None, "version": HORS_PERIMETRE})
        return resultats
