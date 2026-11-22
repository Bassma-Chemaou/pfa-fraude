"""
etape4_modele_final.py – Étape 4 : modèle final, niveaux de risque, SHAP et export.

Cahier des charges :
  F3 / F4  Prédiction et indicateur de risque
  F6       Interprétation des prédictions (SHAP)
  §8.3     Niveaux de risque faible / modéré / élevé
  §10.1    Métriques, comparaison avec la référence, ERREURS les plus fréquentes, limites
  §11.3    Modèle exploitable depuis l'application sans réentraînement

Corrections par rapport au modèle R3 de l'étape 3 :
  - pagerank_orig retiré (il sert d'indicateur de date) ; PageRank du destinataire RELATIF
  - variables sans effet retirées (le graphe de PaySim est très peu connecté)

Prérequis : avoir lancé l'étape 3 (resultats/etape3/variables.parquet).
Lancement : python -m ml.etape4_modele_final
Résultats : resultats/etape4/ et le modèle dans resultats/modele_final/
"""
import json
import time

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import precision_recall_curve
from xgboost import XGBClassifier

from ml.config import DOSSIER_RESULTATS, GRAINE
from ml.evaluation import evaluer, choisir_seuil
from ml.explication import VARIABLES_FINALES, GROUPES, niveau_risque, expliquer

ENTREE = DOSSIER_RESULTATS / "etape3" / "variables.parquet"
SORTIE = DOSSIER_RESULTATS / "etape4"
MODELE = DOSSIER_RESULTATS / "modele_final"
lignes_synthese = []


def noter(texte=""):
    print(texte)
    lignes_synthese.append(texte)


def ligne(nom, r):
    return (f"{nom:<34} PR-AUC={r['PR-AUC']:.4f}  Precision={r['Precision']:.4f}  Rappel={r['Rappel']:.4f}  "
            f"manquees={r['Fraudes manquees']:>4}  fausses alertes={r['Fausses alertes']:>7,}")


def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    MODELE.mkdir(parents=True, exist_ok=True)
    if not ENTREE.exists():
        raise SystemExit("Lancer d'abord l'étape 3 : python -m ml.etape3_temporel_graphe")

    d = pd.read_parquet(ENTREE)
    # Variables de la transaction (recalculées : simples et instantanées)
    d["est_transfert"] = (d["type"] == "TRANSFER").astype("int8")
    d["log_amount"] = np.log1p(d["amount"])
    X = d[VARIABLES_FINALES].astype("float32")
    y = d["isFraud"].values
    idx = {e: (d["ensemble"] == e).values for e in ["train", "validation", "test"]}
    y_tr, y_va, y_te = y[idx["train"]], y[idx["validation"]], y[idx["test"]]
    poids = (y_tr == 0).sum() / (y_tr == 1).sum()

    # ---------- 1. Modèle final F et test de robustesse F' ----------
    noter(f"=== 1. MODÈLE FINAL ({len(VARIABLES_FINALES)} variables) ET ROBUSTESSE ===")
    experiences = {
        "F  Modele final": VARIABLES_FINALES,
        "F' Sans motif transfert->retrait": [v for v in VARIABLES_FINALES if v != "nb_transferts_meme_montant"],
    }
    modeles, scores_va, scores_te, resultats = {}, {}, {}, {}
    for nom, variables in experiences.items():
        t0 = time.time()
        m = XGBClassifier(n_estimators=400, max_depth=6, learning_rate=0.1, subsample=0.8,
                          colsample_bytree=0.8, tree_method="hist", scale_pos_weight=poids,
                          eval_metric="aucpr", n_jobs=-1, random_state=GRAINE)
        m.fit(X.loc[idx["train"], variables], y_tr)
        scores_va[nom] = m.predict_proba(X.loc[idx["validation"], variables])[:, 1]
        scores_te[nom] = m.predict_proba(X.loc[idx["test"], variables])[:, 1]
        resultats[nom] = evaluer(y_te, scores_te[nom], choisir_seuil(y_va, scores_va[nom]))
        modeles[nom] = m
        noter(ligne(nom, resultats[nom]) + f"  ({time.time() - t0:.0f} s)")

    comparaison = DOSSIER_RESULTATS / "etape3" / "comparaison_test.csv"
    if comparaison.exists():
        rappel = pd.read_csv(comparaison, index_col=0)
        for nom in ["R0 Realiste - reference", "R3 Realiste + temporel + graphe"]:
            noter(ligne(nom + " (étape 3)", rappel.loc[nom]))

    modele = modeles["F  Modele final"]
    s_va, s_te = scores_va["F  Modele final"], scores_te["F  Modele final"]

    # ---------- 2. Niveaux de risque (seuils choisis sur la validation) ----------
    seuil_alerte = choisir_seuil(y_va, s_va)                       # >= 95 % des fraudes
    p, _, t = precision_recall_curve(y_va, s_va)
    ok = np.where(p[:-1] >= 0.80)[0]                                # >= 80 % d'alertes justes
    seuil_eleve = max(float(t[ok[0]]) if len(ok) else 0.70, seuil_alerte + 1e-6)

    niveaux = np.array([niveau_risque(s, seuil_alerte, seuil_eleve)[0] for s in s_te])
    noter("\n=== 2. NIVEAUX DE RISQUE (seuils fixés sur la validation) ===")
    noter(f"Seuil d'alerte (faible -> modéré) : {seuil_alerte:.4f}  [au moins 95 % des fraudes détectées]")
    noter(f"Seuil élevé (modéré -> élevé)     : {seuil_eleve:.4f}  [au moins 80 % des alertes sont des fraudes]")
    tab = pd.crosstab(pd.Categorical(niveaux, ["Faible", "Modéré", "Élevé"]), y_te, rownames=["Niveau"])
    tab.columns = ["Normales", "Fraudes"]
    tab["Taux de fraude %"] = (tab["Fraudes"] / tab.sum(axis=1) * 100).round(2)
    tab["Part des fraudes %"] = (tab["Fraudes"] / tab["Fraudes"].sum() * 100).round(1)
    noter("Répartition sur le test :\n" + tab.to_string())
    nb_alertes = int((s_te >= seuil_alerte).sum())
    noter(f"Alertes : {nb_alertes:,} sur {len(s_te):,} transactions ({nb_alertes / len(s_te) * 100:.1f} %)")

    fig, ax = plt.subplots(figsize=(10, 4))
    ax.hist(s_te[y_te == 0], bins=60, alpha=0.6, color="#4C78A8", label="Normales", log=True)
    ax.hist(s_te[y_te == 1], bins=60, alpha=0.6, color="#E45756", label="Fraudes", log=True)
    ax.axvline(seuil_alerte, color="#F58518", ls="--", label=f"Seuil d'alerte {seuil_alerte:.2f}")
    ax.axvline(seuil_eleve, color="black", ls="--", label=f"Seuil élevé {seuil_eleve:.2f}")
    ax.set_xlabel("score"); ax.set_title("Scores du modèle final sur le test"); ax.legend()
    fig.tight_layout(); fig.savefig(SORTIE / "01_scores.png", dpi=120); plt.close(fig)

    # ---------- 3. Analyse des erreurs (§10.1) ----------
    test = d[idx["test"]].reset_index(drop=True)
    alerte = s_te >= seuil_alerte
    groupes = np.select([alerte & (y_te == 1), alerte & (y_te == 0), ~alerte & (y_te == 1)],
                        ["Fraudes détectées", "Fausses alertes", "Fraudes manquées"], "Normales")
    noter("\n=== 3. ANALYSE DES ERREURS (test) ===")
    profil = test.assign(groupe=groupes).groupby("groupe").agg(
        nombre=("isFraud", "size"),
        part_TRANSFER=("est_transfert", "mean"),
        montant_median=("amount", "median"),
        motif_transfert_retrait=("nb_transferts_meme_montant", lambda s: (s > 0).mean()),
        destinataire_nouveau=("dest_nouveau", "mean"),
        nuit=("est_nuit", "mean"),
    ).round(3)
    noter(profil.to_string())

    # ---------- 4. SHAP ----------
    X_te = X[idx["test"]].reset_index(drop=True)
    contrib = modele.get_booster().predict(xgb.DMatrix(X_te), pred_contribs=True)
    shap = pd.DataFrame(contrib[:, :-1], columns=VARIABLES_FINALES)
    imp = shap.abs().mean().sort_values()
    part = imp.groupby(imp.index.map(GROUPES)).sum()
    noter("\n=== 4. EXPLICABILITÉ (SHAP) ===")
    noter("Part de l'explication par groupe : " +
          ", ".join(f"{g} {v / part.sum() * 100:.1f} %" for g, v in part.items()))

    couleurs = {"Transaction": "#4C78A8", "Temporel": "#E45756", "Graphe": "#54A24B"}
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(imp.index, imp.values, color=[couleurs[GROUPES[v]] for v in imp.index])
    ax.set_title("Importance SHAP moyenne – modèle final\n(bleu = transaction, rouge = temporel, vert = graphe)")
    fig.tight_layout(); fig.savefig(SORTIE / "02_shap.png", dpi=120); plt.close(fig)

    def motifs(i):
        return expliquer(X_te.iloc[i].to_dict(), shap.iloc[i].to_dict(), float(test.amount[i]))

    noter("\nTrois alertes expliquées (ce que verra l'analyste) :")
    rng = np.random.default_rng(GRAINE)
    for cible in [1, 1, 0]:
        candidats = np.where(alerte & (y_te == cible))[0]
        i = int(rng.choice(candidats))
        niv, _ = niveau_risque(s_te[i], seuil_alerte, seuil_eleve)
        noter(f"- Transaction {test.idTransaction[i]} | {test.type[i]} | {test.amount[i]:,.2f} DH | "
              f"score {s_te[i]:.3f} | niveau {niv} | réalité : {'FRAUDE' if y_te[i] else 'normale'}")
        for f in motifs(i):
            noter(f"     {f['poids_pct']:5.1f} %  [{f['groupe']}] {f['texte']}")

    # ---------- 5. Export pour la plateforme ----------
    joblib.dump(modele, MODELE / "modele_final.joblib")
    config = {
        "modele": "XGBoost", "variables": VARIABLES_FINALES,
        "seuil_alerte": seuil_alerte, "seuil_eleve": seuil_eleve,
        "signification_score": "Indicateur de risque entre 0 et 1 servant à classer les transactions ; "
                               "ce n'est pas une probabilité calibrée.",
        "resultats_test": resultats,
    }
    (MODELE / "config_modele.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2, default=float), encoding="utf-8")

    sortie = test[["idTransaction", "step", "type", "amount", "nameOrig", "oldbalanceOrg",
                   "newbalanceOrig", "nameDest", "oldbalanceDest", "newbalanceDest", "isFraud"]].copy()
    sortie["score"] = s_te
    sortie["niveau"] = niveaux
    sortie["motifs"] = [json.dumps(motifs(i), ensure_ascii=False) if alerte[i] else None
                        for i in range(len(sortie))]
    sortie.to_parquet(MODELE / "transactions_test_scorees.parquet", index=False)

    (SORTIE / "synthese.txt").write_text("\n".join(lignes_synthese), encoding="utf-8")
    print(f"\nRésultats : {SORTIE}\nModèle exporté : {MODELE}")


if __name__ == "__main__":
    main()
