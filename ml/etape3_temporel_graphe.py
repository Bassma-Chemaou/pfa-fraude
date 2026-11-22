"""
etape3_temporel_graphe.py – Étape 3 : variables temporelles et de graphe, modèle enrichi.

Démarche de l'encadrante, points 5 et 6 :
  5. Construire les caractéristiques temporelles et les caractéristiques du graphe
  6. Entraîner le modèle enrichi et comparer sur le MÊME jeu de test

Cahier des charges §7.5 : mesurer l'apport des informations temporelles et relationnelles.

Deux scénarios (décidés à l'étape 2, car les soldes sont un artefact de PaySim) :
  Réaliste : type + montant            -> + temporel, + graphe, + les deux
  Complet  : les 10 variables de l'étape 2 -> + temporel + graphe

Lancement : python -m ml.etape3_temporel_graphe   (environ 10 minutes)
Résultats : resultats/etape3/
"""
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve
from xgboost import XGBClassifier

from ml.chargement import charger_transactions
from ml.config import CHEMIN_CSV, DOSSIER_RESULTATS, GRAINE
from ml.evaluation import evaluer, choisir_seuil
from ml.pretraitement import preparer, decouper_chronologiquement, variables_reference
from ml.variables import calculer_variables, VARIABLES_TEMPORELLES, VARIABLES_GRAPHE

SORTIE = DOSSIER_RESULTATS / "etape3"
lignes_synthese = []

VAR_REALISTE = ["est_transfert", "log_amount"]
VAR_COMPLET = ["est_transfert", "log_amount", "log_oldbalanceOrg", "log_newbalanceOrig",
               "log_oldbalanceDest", "log_newbalanceDest", "erreurSoldeOrig", "erreurSoldeDest",
               "compte_vide", "dest_soldes_nuls"]
EXPERIENCES = {
    "R0 Realiste - reference": VAR_REALISTE,
    "R1 Realiste + temporel": VAR_REALISTE + VARIABLES_TEMPORELLES,
    "R2 Realiste + graphe": VAR_REALISTE + VARIABLES_GRAPHE,
    "R3 Realiste + temporel + graphe": VAR_REALISTE + VARIABLES_TEMPORELLES + VARIABLES_GRAPHE,
    "C0 Complet - reference": VAR_COMPLET,
    "C1 Complet + temporel + graphe": VAR_COMPLET + VARIABLES_TEMPORELLES + VARIABLES_GRAPHE,
}


def noter(texte=""):
    print(texte)
    lignes_synthese.append(texte)


def nouveau_xgboost(poids):
    return XGBClassifier(n_estimators=400, max_depth=6, learning_rate=0.1, subsample=0.8,
                         colsample_bytree=0.8, tree_method="hist", scale_pos_weight=poids,
                         eval_metric="aucpr", n_jobs=-1, random_state=GRAINE)


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)

    # ---------- 1. Variables sur le fichier complet (tous types) ----------
    df, _ = charger_transactions(CHEMIN_CSV)
    t0 = time.time()
    df = calculer_variables(df)
    noter(f"Variables temporelles et de graphe calculées en {time.time() - t0:.0f} s")

    # ---------- 2. Même préparation et même découpage qu'à l'étape 2 ----------
    d, _ = preparer(df)
    del df
    d, fin_train, fin_val = decouper_chronologiquement(d)
    noter(f"Coupures : {fin_train} et {fin_val} (attendu : 322 et 376)")

    X = pd.concat([variables_reference(d), d[VARIABLES_TEMPORELLES + VARIABLES_GRAPHE]],
                  axis=1).astype("float32")
    y = d["isFraud"].values
    idx = {e: (d["ensemble"] == e).values for e in ["train", "validation", "test"]}
    y_tr, y_va, y_te = y[idx["train"]], y[idx["validation"]], y[idx["test"]]

    # ---------- 3. Les nouvelles variables séparent-elles les fraudes ? ----------
    noter("\n=== MOYENNE DES NOUVELLES VARIABLES (entraînement) ===")
    moyennes = X[idx["train"]].assign(isFraud=y_tr).groupby("isFraud")[
        VARIABLES_TEMPORELLES + VARIABLES_GRAPHE].mean().T
    moyennes.columns = ["Normales", "Fraudes"]
    noter(moyennes.round(4).to_string())

    # ---------- 4. Les 6 expériences, même algorithme, même test ----------
    noter("\n=== COMPARAISON SUR LE MÊME JEU DE TEST ===")
    poids = (y_tr == 0).sum() / (y_tr == 1).sum()
    resultats, scores_te, modeles = {}, {}, {}
    for nom, variables in EXPERIENCES.items():
        t0 = time.time()
        m = nouveau_xgboost(poids).fit(X.loc[idx["train"], variables], y_tr)
        seuil = choisir_seuil(y_va, m.predict_proba(X.loc[idx["validation"], variables])[:, 1])
        scores_te[nom] = m.predict_proba(X.loc[idx["test"], variables])[:, 1]
        resultats[nom] = evaluer(y_te, scores_te[nom], seuil)
        modeles[nom] = m
        r = resultats[nom]
        noter(f"{nom:<33} PR-AUC={r['PR-AUC']:.4f}  Rappel={r['Rappel']:.4f}  "
              f"manquees={r['Fraudes manquees']:>4}  fausses alertes={r['Fausses alertes']:>7,}  "
              f"({time.time() - t0:.0f} s)")

    tableau = pd.DataFrame(resultats).T
    tableau.to_csv(SORTIE / "comparaison_test.csv")

    g = tableau["PR-AUC"].astype(float).values
    noter("\n=== APPORT DU TEMPS ET DU GRAPHE (gain de PR-AUC) ===")
    noter(f"Réaliste + temporel          : {g[1] - g[0]:+.4f}")
    noter(f"Réaliste + graphe            : {g[2] - g[0]:+.4f}")
    noter(f"Réaliste + temporel + graphe : {g[3] - g[0]:+.4f}")
    noter(f"Complet + temporel + graphe  : {g[5] - g[4]:+.4f}")

    # ---------- 5. Graphiques ----------
    couleurs = ["#9ecae9", "#6baed6", "#3182bd", "#08519c", "#fdae6b", "#e6550d"]
    fig, axes = plt.subplots(1, 2, figsize=(15, 5))
    for (nom, s), c in zip(scores_te.items(), couleurs):
        p, r, _ = precision_recall_curve(y_te, s)
        axes[0].plot(r, p, color=c, lw=2, label=f"{nom} ({resultats[nom]['PR-AUC']:.3f})")
    axes[0].set_xlabel("Rappel"); axes[0].set_ylabel("Précision")
    axes[0].set_title("Courbes précision-rappel – même jeu de test"); axes[0].legend(fontsize=8)
    axes[1].barh(list(EXPERIENCES), g, color=couleurs)
    axes[1].invert_yaxis(); axes[1].set_xlim(0, 1.1); axes[1].set_title("PR-AUC sur le test")
    for i, v in enumerate(g):
        axes[1].text(v + 0.01, i, f"{v:.3f}", va="center")
    fig.tight_layout(); fig.savefig(SORTIE / "01_comparaison.png", dpi=120); plt.close(fig)

    nom = "R3 Realiste + temporel + graphe"
    imp = pd.Series(modeles[nom].feature_importances_, index=EXPERIENCES[nom]).sort_values()
    coul = ["#E45756" if v in VARIABLES_TEMPORELLES else "#54A24B" if v in VARIABLES_GRAPHE
            else "#4C78A8" for v in imp.index]
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.barh(imp.index, imp.values, color=coul)
    ax.set_title(f"Importance des variables – {nom}\n(bleu = transaction, rouge = temporel, vert = graphe)")
    fig.tight_layout(); fig.savefig(SORTIE / "02_importance_R3.png", dpi=120); plt.close(fig)
    noter("\nVariables les plus importantes (R3) : " + ", ".join(imp.index[::-1][:5]))
    noter("Variables sans effet (R3) : " + (", ".join(imp.index[imp.values == 0]) or "aucune"))

    # ---------- 6. Sauvegarde des variables pour l'étape 4 ----------
    colonnes = ["idTransaction", "step", "type", "amount", "nameOrig", "oldbalanceOrg",
                "newbalanceOrig", "nameDest", "oldbalanceDest", "newbalanceDest", "isFraud",
                "ensemble", "pagerank_dest_relatif"] + VARIABLES_TEMPORELLES + VARIABLES_GRAPHE
    d[colonnes].to_parquet(SORTIE / "variables.parquet", index=False)
    (SORTIE / "synthese.txt").write_text("\n".join(lignes_synthese), encoding="utf-8")
    print(f"\nRésultats enregistrés dans : {SORTIE}")


if __name__ == "__main__":
    main()
