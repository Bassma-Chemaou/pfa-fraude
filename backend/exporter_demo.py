"""
exporter_demo.py – Fabrique la petite base de démonstration pour la version EN LIGNE.

À lancer sur le PC (là où se trouvent la base complète, le modèle et les variables) :
    python -m backend.exporter_demo                 (24 heures de transactions, 6 déjà analysées)
    python -m backend.exporter_demo --heures 12 --preanalyse 4

Ce que fait le script :
  1. copie les N premières heures de la période de test (transactions, comptes, structures),
     les utilisateurs (sauf les clients) et les paramètres dans data/demo.db ;
  2. fait tourner le VRAI modèle XGBoost sur ces transactions et enregistre les scores et les
     motifs SHAP (table predictions_precalculees) : en ligne, pas besoin de XGBoost ni de PaySim ;
  3. analyse déjà les premières heures (le tableau de bord n'est pas vide à l'ouverture) ;
  4. crée les comptes de démonstration (Expert technique, clients qui ont une alerte).

Le fichier data/demo.db (quelques dizaines de Mo) est ensuite envoyé sur GitHub et utilisé par Render.
"""
import argparse
import json
from pathlib import Path

from backend.base import connexion, creer_tables
from backend.config import CHEMIN_BASE, RACINE

SORTIE = RACINE / "data" / "demo.db"
SEUIL_MOTIFS = 0.05      # motifs SHAP calculés dès ce score : l'Expert peut baisser le seuil d'alerte en ligne


def copier(source, cible, table, where="", valeurs=()):
    lignes = source.execute(f"SELECT * FROM {table} {where}", valeurs).fetchall()
    if lignes:
        colonnes = lignes[0].keys()
        cible.executemany(f"INSERT OR REPLACE INTO {table} ({', '.join(colonnes)}) VALUES ({', '.join('?' * len(colonnes))})",
                          [tuple(l) for l in lignes])
    return len(lignes)


def main():
    arguments = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    arguments.add_argument("--heures", type=int, default=24, help="heures de transactions à copier")
    arguments.add_argument("--preanalyse", type=int, default=6, help="heures déjà analysées à l'ouverture")
    a = arguments.parse_args()

    if not CHEMIN_BASE.exists():
        raise SystemExit(f"Base complète introuvable : {CHEMIN_BASE} (lancer d'abord python -m backend.charger_donnees)")
    if SORTIE.exists():
        SORTIE.unlink()
    source, cible = connexion(CHEMIN_BASE), connexion(SORTIE)
    creer_tables(cible)

    premier = source.execute("SELECT MIN(step) FROM transactions").fetchone()[0]
    dernier = premier + a.heures - 1
    fenetre = ("WHERE step BETWEEN ? AND ?", (premier, dernier))

    # 1. Données de la fenêtre. Les transactions pointent vers le registre des imports de la base
    # complète (id_import), qui n'est pas copié : on désactive le contrôle le temps de la copie,
    # puis on efface ce lien (la base de démo n'a pas d'import).
    cible.execute("PRAGMA foreign_keys = OFF")
    n_tx = copier(source, cible, "transactions", *fenetre)
    cible.execute("UPDATE transactions SET traitee = 0, id_import = NULL")
    cible.commit()
    cible.execute("PRAGMA foreign_keys = ON")
    comptes = {c for r in cible.execute("SELECT compte_emetteur, compte_destinataire FROM transactions") for c in r}
    lignes = [tuple(r) for r in source.execute("SELECT * FROM comptes") if r["id_compte"] in comptes]
    cible.executemany("INSERT OR REPLACE INTO comptes VALUES (?, ?, ?, ?)", lignes)
    n_st = copier(source, cible, "structures", "WHERE step_fin BETWEEN ? AND ?", (premier, dernier))
    copier(source, cible, "utilisateurs", "WHERE role != 'Client'")
    copier(source, cible, "parametres")
    cible.commit()
    print(f"Copié : {n_tx:,} transactions (heures {premier} à {dernier}), {len(lignes):,} comptes, {n_st:,} structures")

    # 2. Scores du vrai modèle
    from backend.moteur import MoteurDetection
    moteur = MoteurDetection()
    seuil_eleve = float(cible.execute("SELECT valeur FROM parametres WHERE cle = 'seuil_eleve'").fetchone()[0])
    for step in range(premier, dernier + 1):
        ids = [r[0] for r in cible.execute("SELECT id FROM transactions WHERE step = ?", (step,))]
        res = moteur.analyser(ids, SEUIL_MOTIFS, seuil_eleve)
        cible.executemany("INSERT OR REPLACE INTO predictions_precalculees VALUES (?, ?, ?, ?)",
                          [(i, r["score"], json.dumps(r["motifs"], ensure_ascii=False) if r["motifs"] else None, r["version"])
                           for i, r in res.items()])
        cible.commit()
        print(f"  heure {step} : {len(ids):,} transactions notées", end="\r")
    print()

    # 3. Premières heures déjà analysées (avec le moteur précalculé, comme en ligne)
    from backend.moteur_precalcule import MoteurPrecalcule
    from backend.traitement import analyser_step
    import backend.moteur_precalcule as mp
    mp.connexion = lambda: connexion(SORTIE)           # le moteur lit la base de démo
    for step in range(premier, premier + a.preanalyse):
        analyser_step(cible, MoteurPrecalcule(), step)
    print(f"Pré-analyse : {a.preanalyse} heure(s), {cible.execute('SELECT COUNT(*) FROM alertes').fetchone()[0]:,} alertes")

    # 4. Comptes de démonstration
    from backend.migrer_v2 import creer_comptes_demo
    for nom, mdp, role in creer_comptes_demo(cible):
        print(f"Compte de démonstration : {role:<17} {nom:<14} / {mdp}")
    cible.commit()
    cible.execute("VACUUM")
    cible.close(); source.close()
    print(f"Base de démonstration prête : {SORTIE} ({Path(SORTIE).stat().st_size / 1e6:.1f} Mo)")


if __name__ == "__main__":
    main()
