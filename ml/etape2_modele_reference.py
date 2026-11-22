"""
etape2_modele_reference.py – Étape 2 : prétraitement et modèle de référence.

Démarche de l'encadrante, points 1 à 4 :
  1. Trier selon step et séparer chronologiquement train / validation / test
  2. Préparer les variables du modèle de référence
  3. Traiter le déséquilibre UNIQUEMENT sur l'entraînement
  4. Entraîner et évaluer un premier classifieur

Cahier des charges : §10.1 (modèles vérifiés sur des données distinctes,
métriques, comparaison avec une solution de référence), §11.4 (chronologie).

Lancement : python -m ml.etape2_modele_reference
Résultats : resultats/etape2/
"""
import json
import time

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, precision_recall_curve
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from ml.chargement import charger_transactions
from ml.config import CHEMIN_CSV, DOSSIER_RESULTATS, GRAINE
from ml.evaluation import evaluer, choisir_seuil
from ml.pretraitement import (preparer, decouper_chronologiquement,
                              variables_reference, sous_echantillonner)

SORTIE = DOSSIER_RESULTATS / "etape2"
lignes_synthese = []


def noter(texte=""):
    print(texte)
    lignes_synthese.append(texte)


def ligne_metriques(nom, m):
    return (f"{nom:<24} PR-AUC={m['PR-AUC']:.4f}  Precision={m['Precision']:.4f}  "
            f"Rappel={m['Rappel']:.4f}  F1={m['F1']:.4f}  "
            f"manquees={m['Fraudes manquees']}  fausses alertes={m['Fausses alertes']}")


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)

    # ---------- 1. Préparation et découpage ----------
    df, _ = charger_transactions(CHEMIN_CSV)
    d, infos = preparer(df)
    del df
    d, step_fin_train, step_fin_val = decouper_chronologiquement(d)

    noter("=== 1. PRÉPARATION ===")
    noter(f"Lignes de départ          : {infos['lignes_depart']:,}")
    noter(f"Après filtrage des types  : {infos['apres_filtrage_types']:,} (TRANSFER + CASH_OUT)")
    noter(f"Montants nuls supprimés   : {infos['montants_nuls_supprimes']}")
    noter(f"Lignes finales            : {infos['lignes_finales']:,} dont {infos['fraudes']:,} fraudes")

    noter("\n=== 2. DÉCOUPAGE CHRONOLOGIQUE ===")
    noter(f"Coupures : train <= step {step_fin_train} < validation <= step {step_fin_val} < test")
    for e in ["train", "validation", "test"]:
        x = d[d["ensemble"] == e]
        noter(f"{e:<11}: steps {x.step.min():>3}-{x.step.max():<3} | {len(x):>9,} lignes | "
              f"{int(x.isFraud.sum()):>5,} fraudes | taux {x.isFraud.mean() * 100:.3f} %")

    # ---------- 2. Variables ----------
    X = variables_reference(d)
    y = d["isFraud"].values
    idx = {e: (d["ensemble"] == e).values for e in ["train", "validation", "test"]}
    X_tr, y_tr = X[idx["train"]], y[idx["train"]]
    X_va, y_va = X[idx["validation"]], y[idx["validation"]]
    X_te, y_te = X[idx["test"]], y[idx["test"]]
    noter(f"\nVariables ({X.shape[1]}) : {list(X.columns)}")

    # ---------- 3. Déséquilibre (entraînement seulement) ----------
    poids = (y_tr == 0).sum() / (y_tr == 1).sum()
    X_tr_sous, y_tr_sous = sous_echantillonner(X_tr, y_tr, ratio_normales=10, graine=GRAINE)
    noter("\n=== 3. DÉSÉQUILIBRE (entraînement uniquement) ===")
    noter(f"Pondération : une fraude pèse {poids:,.1f} fois une transaction normale")
    noter(f"Sous-échantillonnage : {len(y_tr_sous):,} lignes ({int(y_tr_sous.sum()):,} fraudes)")

    # ---------- 4. Trois classifieurs comparés sur la validation ----------
    modeles = {
        "Regression logistique": (
            make_pipeline(StandardScaler(), LogisticRegression(class_weight="balanced", max_iter=1000)),
            X_tr, y_tr),
        "Random Forest": (
            RandomForestClassifier(n_estimators=200, min_samples_leaf=2, n_jobs=-1, random_state=GRAINE),
            X_tr_sous, y_tr_sous),
        "XGBoost": (
            XGBClassifier(n_estimators=400, max_depth=6, learning_rate=0.1, subsample=0.8,
                          colsample_bytree=0.8, tree_method="hist", scale_pos_weight=poids,
                          eval_metric="aucpr", n_jobs=-1, random_state=GRAINE),
            X_tr, y_tr),
    }
    noter("\n=== 4. COMPARAISON SUR LA VALIDATION (seuil 0,5) ===")
    scores_va, res_va = {}, {}
    for nom, (modele, Xa, ya) in modeles.items():
        t0 = time.time()
        modele.fit(Xa, ya)
        scores_va[nom] = modele.predict_proba(X_va)[:, 1]
        res_va[nom] = evaluer(y_va, scores_va[nom])
        noter(ligne_metriques(nom, res_va[nom]) + f"  ({time.time() - t0:.0f} s)")

    fig, ax = plt.subplots(figsize=(7, 5))
    for nom, s in scores_va.items():
        p, r, _ = precision_recall_curve(y_va, s)
        ax.plot(r, p, label=f"{nom} (PR-AUC={res_va[nom]['PR-AUC']:.3f})")
    ax.set_xlabel("Rappel"); ax.set_ylabel("Précision")
    ax.set_title("Courbes précision-rappel – validation"); ax.legend()
    fig.tight_layout(); fig.savefig(SORTIE / "01_courbes_pr_validation.png", dpi=120); plt.close(fig)

    # ---------- 5. Choix du modèle et du seuil (validation) ----------
    meilleur = max(res_va, key=lambda n: res_va[n]["PR-AUC"])
    modele = modeles[meilleur][0]
    seuil = choisir_seuil(y_va, scores_va[meilleur])
    noter(f"\nModèle retenu (meilleure PR-AUC validation) : {meilleur}")
    noter(f"Seuil d'alerte (rappel >= 95 %, plafonné à 0,5) : {seuil:.4f}")

    # ---------- 6. Évaluation finale sur le test (une seule fois) ----------
    score_te = modele.predict_proba(X_te)[:, 1]
    res_te = evaluer(y_te, score_te, seuil)
    noter("\n=== 5. ÉVALUATION FINALE SUR LE TEST ===")
    noter(ligne_metriques(meilleur, res_te))

    cm = confusion_matrix(y_te, (score_te >= seuil).astype(int))
    fig, ax = plt.subplots(figsize=(5, 4))
    ax.imshow(cm, cmap="Blues")
    for (i, j), v in np.ndenumerate(cm):
        ax.text(j, i, f"{v:,}", ha="center", va="center", fontsize=12)
    ax.set_xticks([0, 1], ["Prédit normale", "Prédit fraude"])
    ax.set_yticks([0, 1], ["Vraie normale", "Vraie fraude"])
    ax.set_title("Matrice de confusion – test")
    fig.tight_layout(); fig.savefig(SORTIE / "02_confusion_test.png", dpi=120); plt.close(fig)

    # Importance des variables (coefficients si régression logistique)
    m = modele[-1] if hasattr(modele, "steps") else modele
    imp = m.feature_importances_ if hasattr(m, "feature_importances_") else np.abs(m.coef_[0])
    ordre = np.argsort(imp)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.barh(np.array(X.columns)[ordre], imp[ordre], color="#4C78A8")
    ax.set_title(f"Importance des variables – {meilleur}")
    fig.tight_layout(); fig.savefig(SORTIE / "03_importance.png", dpi=120); plt.close(fig)
    noter("\nVariables les plus importantes : " + ", ".join(np.array(X.columns)[ordre[::-1][:3]]))

    # ---------- 7. Sauvegarde ----------
    joblib.dump(modele, SORTIE / "modele_reference.joblib")
    infos_json = {
        "modele": meilleur, "seuil": seuil, "variables": list(X.columns),
        "step_fin_train": step_fin_train, "step_fin_val": step_fin_val,
        "resultats_validation": res_va, "resultats_test": res_te,
    }
    (SORTIE / "infos_reference.json").write_text(
        json.dumps(infos_json, ensure_ascii=False, indent=2, default=float), encoding="utf-8")
    (SORTIE / "synthese.txt").write_text("\n".join(lignes_synthese), encoding="utf-8")
    print(f"\nRésultats enregistrés dans : {SORTIE}")


if __name__ == "__main__":
    main()
