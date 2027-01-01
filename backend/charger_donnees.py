"""
charger_donnees.py – Crée la base de la plateforme et y charge les données de démonstration.

Cahier des charges : scénario 1 (importation et préparation), §13.2 (données clients
FICTIVES), §12.3 (modèle de données).

Contenu chargé :
  - les utilisateurs par défaut (Administrateur, Analyste, Expert technique) et quelques
    clients de démonstration (comptes PaySim, voir backend/migrer_v2.py)
  - toutes les transactions (tous types) de la PÉRIODE DE TEST (steps 377 à 743), jamais vues
    par le modèle pendant l'entraînement ; elles seront « rejouées » en temps réel (étape 8)
  - les comptes de ces transactions, avec des coordonnées client fictives (domaine .test)
  - les structures suspectes de cette période (étape 5)

Prérequis : étapes 4 et 5 lancées (resultats/modele_final/).
Lancement : python -m backend.charger_donnees      (ATTENTION : recrée la base à zéro)
"""
import json
import zlib

import pandas as pd

from backend.base import connexion, creer_tables, journaliser, maintenant
from backend.config import (CHEMIN_BASE, CSV_PAYSIM, DOSSIER_MODELE,
                            ADMIN, ANALYSTE)
from backend.outils import date_heure
from backend.utilisateurs import creer_utilisateur, modifier_parametre
from ml.chargement import charger_transactions
from ml.pretraitement import preparer, decouper_chronologiquement

UTILISATEURS_DEFAUT = [
    ("admin", "Administrateur de la plateforme", "Admin2026!", ADMIN),
    ("analyste", "Analyste fraude", "Analyste2026!", ANALYSTE),
]


def coordonnees_fictives(compte):
    """Coordonnées de TEST, déterministes, jamais réelles (domaine réservé .test)."""
    numero = zlib.crc32(compte.encode()) % 100_000_000
    return (f"Client {compte}", f"{compte.lower()}@client.exemple.test", f"+212 6{numero:08d}")


def main():
    for f in ["transactions_test_scorees.parquet", "structures.parquet", "config_modele.json"]:
        if not (DOSSIER_MODELE / f).exists():
            raise SystemExit(f"Fichier manquant : {DOSSIER_MODELE / f} (lancer les étapes 4 et 5)")

    CHEMIN_BASE.parent.mkdir(parents=True, exist_ok=True)
    if CHEMIN_BASE.exists():
        CHEMIN_BASE.unlink()
        print(f"Ancienne base supprimée : {CHEMIN_BASE}")
    conn = connexion()
    creer_tables(conn)

    # 1. Utilisateurs et paramètres (seuils issus du modèle final)
    for nom, complet, mdp, role in UTILISATEURS_DEFAUT:
        creer_utilisateur(conn, nom, complet, mdp, role)
    config = json.loads((DOSSIER_MODELE / "config_modele.json").read_text(encoding="utf-8"))
    modifier_parametre(conn, "seuil_alerte", f"{config['seuil_alerte']:.4f}", "système")
    modifier_parametre(conn, "seuil_eleve", f"{config['seuil_eleve']:.4f}", "système")
    print("Utilisateurs créés : admin / Admin2026!  et  analyste / Analyste2026!")

    # 2. Transactions de la période de test (avec contrôle qualité du fichier)
    df, rapport = charger_transactions(CSV_PAYSIM)
    d, _ = preparer(df)
    _, _, step_fin_val = decouper_chronologiquement(d)
    del d
    test = df[df["step"] > step_fin_val]
    cur = conn.execute("INSERT INTO imports (utilisateur, nom_fichier, nb_lignes, statut, messages, date) "
                       "VALUES (?, ?, ?, ?, ?, ?)",
                       ("système", CSV_PAYSIM.name, len(df), "Accepté",
                        json.dumps(rapport["avertissements"], ensure_ascii=False), maintenant()))
    id_import = cur.lastrowid
    lignes = [(int(r.idTransaction), int(r.step), date_heure(r.step), str(r.type), float(r.amount),
               r.nameOrig, r.nameDest, float(r.oldbalanceOrg), float(r.newbalanceOrig),
               float(r.oldbalanceDest), float(r.newbalanceDest), int(r.isFraud), id_import)
              for r in test.itertuples(index=False)]
    conn.executemany("INSERT INTO transactions (id, step, date_heure, type, montant, compte_emetteur, "
                     "compte_destinataire, solde_avant_emetteur, solde_apres_emetteur, solde_avant_dest, "
                     "solde_apres_dest, fraude_reelle, id_import) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", lignes)
    print(f"Transactions chargées : {len(lignes):,} (steps {step_fin_val + 1} à {test['step'].max()})")

    # 3. Comptes et coordonnées fictives
    comptes = pd.unique(pd.concat([test["nameOrig"], test["nameDest"]]).astype(str))
    conn.executemany("INSERT INTO comptes VALUES (?, ?, ?, ?)",
                     [(c, *coordonnees_fictives(c)) for c in comptes])
    print(f"Comptes chargés : {len(comptes):,} (coordonnées fictives)")
    del df, test

    # 4. Structures suspectes de la période de test
    st = pd.read_parquet(DOSSIER_MODELE / "structures.parquet")
    st = st[st["step_fin"] > step_fin_val]
    conn.executemany("INSERT INTO structures VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     [(int(s.idStructure), s.structure, json.dumps(list(s.comptes)),
                       json.dumps([int(i) for i in s.transactions]), int(s.step_debut), int(s.step_fin),
                       float(s.montant_total), s.description) for s in st.itertuples(index=False)])
    print(f"Structures chargées : {len(st):,}")

    conn.commit()
    from backend.migrer_v2 import creer_comptes_demo
    for nom, mdp, role in creer_comptes_demo(conn):
        print(f"Compte de démonstration : {role} – {nom} / {mdp}")
    journaliser(conn, "système", "Chargement initial des données",
                {"transactions": len(lignes), "comptes": len(comptes), "structures": len(st)})
    conn.close()
    print(f"Base prête : {CHEMIN_BASE}")


if __name__ == "__main__":
    main()
