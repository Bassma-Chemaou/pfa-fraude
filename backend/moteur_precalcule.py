"""
moteur_precalcule.py – Moteur de détection pour la version EN LIGNE de la démonstration.

Sur un hébergement gratuit, on ne peut déployer ni PaySim (470 Mo) ni les variables de l'étape 3.
Le script backend/exporter_demo.py fait donc tourner le VRAI modèle XGBoost sur le PC, pour
quelques heures de transactions, et enregistre les scores et les motifs SHAP dans la table
predictions_precalculees. Ce moteur les relit : les résultats affichés en ligne sont exactement
ceux du modèle final. Les niveaux de risque sont recalculés avec les seuils ACTUELS : si
l'Expert technique change un seuil, l'effet est visible en ligne aussi.
"""
import json

from backend.base import connexion
from ml.explication import niveau_risque


class MoteurPrecalcule:
    version = "XGBoost – modèle final (13 variables), scores précalculés"

    def analyser(self, ids, seuil_alerte, seuil_eleve, variables_supplementaires=None):
        conn = connexion()
        try:
            lignes = {}
            for debut in range(0, len(ids), 900):            # SQLite : 999 valeurs au plus par requête
                lot = list(ids[debut:debut + 900])
                for r in conn.execute(f"SELECT * FROM predictions_precalculees WHERE id_transaction IN "
                                      f"({','.join('?' * len(lot))})", lot):
                    lignes[r["id_transaction"]] = r
        finally:
            conn.close()
        resultats = {}
        for i in ids:
            r = lignes.get(i)
            if r is None:
                resultats[int(i)] = {"score": 0.0, "niveau": "Faible", "statut": "Normale", "motifs": None,
                                     "version": "Hors périmètre du modèle"}
                continue
            niveau, statut = niveau_risque(r["score"], seuil_alerte, seuil_eleve)
            motifs = json.loads(r["motifs"]) if (r["motifs"] and statut == "Suspecte") else None
            resultats[int(i)] = {"score": r["score"], "niveau": niveau, "statut": statut, "motifs": motifs,
                                 "version": r["version"] or self.version}
        return resultats
