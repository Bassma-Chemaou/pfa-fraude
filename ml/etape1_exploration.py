"""
etape1_exploration.py – Étape 1 : exploration du dataset PaySim.

Cahier des charges §11.3 : structure, volume, montants, types d'opérations,
proportion de fraudes, caractéristiques temporelles, relations entre comptes,
incohérences et limites du dataset.

Lancement (depuis la racine du projet) :
    python -m ml.etape1_exploration

Résultats : resultats/etape1/ (graphiques .png + synthese.txt)
"""
import matplotlib
matplotlib.use("Agg")  # enregistre les graphiques sans les afficher
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from ml.chargement import telecharger_paysim, charger_transactions
from ml.config import DOSSIER_RESULTATS

SORTIE = DOSSIER_RESULTATS / "etape1"
BLEU, ROUGE = "#4C78A8", "#E45756"
lignes_synthese = []


def noter(texte=""):
    """Affiche une ligne et la garde pour le fichier synthese.txt."""
    print(texte)
    lignes_synthese.append(texte)


def sauver(fig, nom):
    fig.tight_layout()
    fig.savefig(SORTIE / nom, dpi=120)
    plt.close(fig)


# ---------------------------------------------------------------------------
def structure_et_qualite(df, rapport):
    noter("=== 1. STRUCTURE ET QUALITÉ ===")
    noter(f"Transactions : {len(df):,}")
    noter(f"Colonnes     : {df.shape[1] - 1} (+ idTransaction ajouté)")
    noter(f"Mémoire      : {df.memory_usage(deep=True).sum() / 1e6:,.0f} Mo")
    noter(f"Valeurs manquantes : {int(df.isna().sum().sum())}")
    noter(f"Fichier valide : {rapport['valide']}")
    for a in rapport["avertissements"]:
        noter(f"  Avertissement : {a}")


def variable_cible(df):
    noter("\n=== 2. FRAUDES (variable cible isFraud) ===")
    nb = df["isFraud"].value_counts()
    noter(f"Normales : {nb[0]:,} ({nb[0] / len(df) * 100:.2f} %)")
    noter(f"Fraudes  : {nb[1]:,} ({nb[1] / len(df) * 100:.2f} %)")
    noter(f"Ratio    : 1 fraude pour {nb[0] / nb[1]:,.0f} transactions normales")

    fig, ax = plt.subplots(figsize=(5, 4))
    ax.bar(["Normales", "Fraudes"], [nb[0], nb[1]], color=[BLEU, ROUGE])
    ax.set_yscale("log")
    ax.set_title("Normales vs fraudes (échelle log)")
    sauver(fig, "01_cible.png")


def types_operations(df):
    noter("\n=== 3. FRAUDES PAR TYPE D'OPÉRATION (« comment ») ===")
    ct = pd.crosstab(df["type"], df["isFraud"])
    ct.columns = ["Normales", "Fraudes"]
    ct["Taux_fraude_%"] = (ct["Fraudes"] / (ct["Normales"] + ct["Fraudes"]) * 100).round(3)
    noter(ct.sort_values("Fraudes", ascending=False).to_string())

    detectees = int(((df.isFraud == 1) & (df.isFlaggedFraud == 1)).sum())
    noter(f"\nRègle isFlaggedFraud : {detectees} fraudes détectées sur {int(df.isFraud.sum()):,}")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    (ct["Normales"] + ct["Fraudes"]).sort_values().plot.barh(ax=axes[0], color=BLEU)
    axes[0].set_title("Transactions par type")
    ct["Fraudes"].sort_values().plot.barh(ax=axes[1], color=ROUGE)
    axes[1].set_title("Fraudes par type")
    sauver(fig, "02_types.png")


def montants(df):
    noter("\n=== 4. MONTANTS ===")
    for val, nom in [(0, "Normales"), (1, "Fraudes")]:
        m = df.loc[df.isFraud == val, "amount"]
        noter(f"{nom:<9}: médiane = {m.median():>12,.0f} | moyenne = {m.mean():>12,.0f} | max = {m.max():>14,.0f}")
    fr = df.loc[df.isFraud == 1, "amount"]
    noter(f"Fraudes au montant maximum ({fr.max():,.0f}) : {int((fr == fr.max()).sum())}")
    noter(f"Fraudes de montant nul : {int((fr == 0).sum())}")

    fig, ax = plt.subplots(figsize=(8, 4))
    for val, coul, nom in [(0, BLEU, "Normales"), (1, ROUGE, "Fraudes")]:
        ax.hist(np.log10(df.loc[df.isFraud == val, "amount"] + 1), bins=60,
                density=True, alpha=0.5, color=coul, label=nom)
    ax.set_xlabel("log10(montant + 1)")
    ax.set_title("Distribution des montants")
    ax.legend()
    sauver(fig, "03_montants.png")


def temps(df):
    noter("\n=== 5. DIMENSION TEMPORELLE (« quand ») ===")
    noter(f"step : de {df.step.min()} à {df.step.max()} (1 step = 1 heure, ≈ {df.step.max() / 24:.0f} jours)")

    par_step = df.groupby("step")["isFraud"].agg(["size", "sum"])
    fig, axes = plt.subplots(2, 1, figsize=(12, 6), sharex=True)
    axes[0].plot(par_step.index, par_step["size"], color=BLEU)
    axes[0].set_title("Transactions par step")
    axes[1].plot(par_step.index, par_step["sum"], color=ROUGE)
    axes[1].set_title("Fraudes par step")
    axes[1].set_xlabel("step")
    sauver(fig, "04_steps.png")

    heure = df["step"] % 24
    par_heure = df.groupby(heure)["isFraud"].agg(["size", "sum"])
    par_heure["taux_%"] = par_heure["sum"] / par_heure["size"] * 100
    h_max = par_heure["taux_%"].idxmax()
    noter(f"Fraudes par heure : entre {par_heure['sum'].min()} et {par_heure['sum'].max()}")
    noter(f"Taux de fraude maximal : {par_heure['taux_%'].max():.2f} % à {h_max}h")

    fig, ax1 = plt.subplots(figsize=(11, 4))
    ax1.bar(par_heure.index, par_heure["size"], color=BLEU, alpha=0.6)
    ax1.set_xlabel("Heure de la journée (step % 24)")
    ax1.set_ylabel("Transactions")
    ax2 = ax1.twinx()
    ax2.plot(par_heure.index, par_heure["taux_%"], color=ROUGE, marker="o")
    ax2.set_ylabel("Taux de fraude (%)")
    ax1.set_title("Activité et taux de fraude selon l'heure")
    sauver(fig, "05_heures.png")


def soldes(df):
    noter("\n=== 6. SOLDES AVANT / APRÈS (TRANSFER + CASH_OUT) ===")
    s = df[df["type"].isin(["TRANSFER", "CASH_OUT"])]
    for val, nom in [(0, "Normales"), (1, "Fraudes")]:
        x = s[s.isFraud == val]
        compte_vide = np.isclose(x.amount, x.oldbalanceOrg).mean() * 100
        dest_nuls = ((x.oldbalanceDest == 0) & (x.newbalanceDest == 0)).mean() * 100
        noter(f"{nom:<9}: compte émetteur vidé = {compte_vide:5.2f} % | soldes destinataire nuls = {dest_nuls:5.2f} %")


def comptes(df):
    noter("\n=== 7. COMPTES ET RELATIONS (« vers qui ») ===")
    nb_orig = df["nameOrig"].value_counts()
    nb_dest = df["nameDest"].value_counts()
    noter(f"Émetteurs distincts     : {len(nb_orig):,}")
    noter(f"Destinataires distincts : {len(nb_dest):,}")
    noter(f"Émetteurs avec une seule transaction : {(nb_orig == 1).mean() * 100:.2f} %")
    noter(f"Transactions reçues par destinataire : moyenne {nb_dest.mean():.2f}, max {nb_dest.max()}")

    tr = df[(df.isFraud == 1) & (df.type == "TRANSFER")]
    co = df[(df.isFraud == 1) & (df.type == "CASH_OUT")]
    paires = tr.merge(co, on=["step", "amount"])
    lien = tr["nameDest"].isin(set(co["nameOrig"])).sum()
    noter(f"Paires TRANSFER → CASH_OUT frauduleux (même step, même montant) : {len(paires):,}")
    noter(f"Dont comptes reliés (destinataire du transfert = émetteur du retrait) : {lien}")


# ---------------------------------------------------------------------------
def main():
    SORTIE.mkdir(parents=True, exist_ok=True)
    chemin = telecharger_paysim()
    df, rapport = charger_transactions(chemin)

    structure_et_qualite(df, rapport)
    variable_cible(df)
    types_operations(df)
    montants(df)
    temps(df)
    soldes(df)
    comptes(df)

    (SORTIE / "synthese.txt").write_text("\n".join(lignes_synthese), encoding="utf-8")
    print(f"\nRésultats enregistrés dans : {SORTIE}")


if __name__ == "__main__":
    main()
