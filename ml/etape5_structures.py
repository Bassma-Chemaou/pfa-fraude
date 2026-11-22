"""
etape5_structures.py – Étape 5 : structures suspectes dans le graphe transactionnel de PaySim.

Cahier des charges :
  §6.4 / §7.4  Concentration, redistribution, transferts circulaires, chaînes,
               relations répétées, transferts rapprochés, hausse d'activité, changement de montant
  §7.5         Ces comportements sont-ils liés à la fraude ? (taux de fraude dans les structures)
  §10.3        Les détecteurs sont validés sur des scénarios synthétiques (tests/test_structures.py)

Lancement : python -m ml.etape5_structures
Résultats : resultats/etape5/ et resultats/modele_final/structures.parquet (pour la plateforme)
"""
import time

import pandas as pd

from ml.chargement import charger_transactions
from ml.config import CHEMIN_CSV, DOSSIER_RESULTATS
from ml.structures import DETECTEURS

SORTIE = DOSSIER_RESULTATS / "etape5"
MODELE = DOSSIER_RESULTATS / "modele_final"
lignes_synthese = []


def noter(texte=""):
    print(texte)
    lignes_synthese.append(texte)


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    MODELE.mkdir(parents=True, exist_ok=True)

    df, _ = charger_transactions(CHEMIN_CSV)
    fraude = dict(zip(df["idTransaction"], df["isFraud"]))
    taux_global = df["isFraud"].mean() * 100

    noter("=== STRUCTURES DÉTECTÉES DANS PAYSIM ===")
    noter(f"(taux de fraude global : {taux_global:.3f} % des transactions)\n")
    toutes = []
    for nom, detecteur in DETECTEURS.items():
        t0 = time.time()
        structures = detecteur(df)
        toutes += structures
        ids = {i for s in structures for i in s["transactions"]}
        avec_fraude = sum(any(fraude[i] for i in s["transactions"]) for s in structures)
        taux = sum(fraude[i] for i in ids) / len(ids) * 100 if ids else 0
        noter(f"{nom:<24} {len(structures):>8,} structures | {len(ids):>9,} transactions | "
              f"{avec_fraude / max(len(structures), 1) * 100:5.1f} % contiennent une fraude | "
              f"taux de fraude {taux:6.2f} %  ({time.time() - t0:.0f} s)")

    resultat = pd.DataFrame(toutes, columns=["structure", "comptes", "transactions", "step_debut",
                                             "step_fin", "montant_total", "description"])
    resultat.insert(0, "idStructure", range(len(resultat)))

    noter("\n=== EXEMPLES ===")
    for nom, groupe in resultat.groupby("structure", sort=False):
        noter(f"- {nom} : {groupe['description'].iloc[0]}")

    noter("\nRappel : ces structures sont des indicateurs de risque, pas des preuves de fraude.")
    noter("Dans PaySim, 99,85 % des émetteurs n'effectuent qu'une seule opération : les structures "
          "qui demandent des comptes relais (cycles, chaînes, redistribution) sont donc très rares. "
          "Les détecteurs sont validés sur des scénarios synthétiques (tests/test_structures.py).")

    resultat.to_parquet(MODELE / "structures.parquet", index=False)
    (SORTIE / "synthese.txt").write_text("\n".join(lignes_synthese), encoding="utf-8")
    print(f"\nRésultats : {SORTIE}\nStructures exportées : {MODELE / 'structures.parquet'}")


if __name__ == "__main__":
    main()
