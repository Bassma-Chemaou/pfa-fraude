"""
structures.py – Détection des structures transactionnelles suspectes.

Cahier des charges :
  §6.4  Concentration des transferts, redistribution des fonds, transferts circulaires,
        chaînes transactionnelles, interactions répétitives
  §7.4  A. augmentation inhabituelle de l'activité   B. transferts successifs rapprochés
        C. concentration et redistribution rapide      D. transactions circulaires
        E. modification du comportement financier
  §10.3 Une structure détectée à un instant donné n'utilise que des transactions passées

Ces structures sont des INDICATEURS DE RISQUE, pas des preuves de fraude.

Chaque détecteur reçoit des transactions (colonnes : idTransaction, step, type, amount,
nameOrig, nameDest) et renvoie une liste de structures. Une structure est un dictionnaire :
  structure, comptes, transactions (identifiants), step_debut, step_fin,
  montant_total, description
Une structure est datée de sa DERNIÈRE transaction (step_fin) : c'est le moment où
elle devient détectable, sans regarder le futur.
"""
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

TOUS_TYPES = ("CASH_IN", "CASH_OUT", "DEBIT", "PAYMENT", "TRANSFER")


# ---------------------------------------------------------------------------
# Outils communs
# ---------------------------------------------------------------------------
def _preparer(df, types):
    """Garde les types demandés et trie dans l'ordre chronologique."""
    t = df[df["type"].astype(str).isin(types)]
    t = t[["idTransaction", "step", "type", "amount", "nameOrig", "nameDest"]]
    return t.sort_values(["step", "idTransaction"], kind="stable").reset_index(drop=True)


def _structure(nom, lignes, comptes, description):
    """Construit le dictionnaire d'une structure à partir de ses transactions (DataFrame)."""
    return {
        "structure": nom,
        "comptes": list(dict.fromkeys(comptes)),          # sans doublon, ordre conservé
        "transactions": [int(i) for i in lignes["idTransaction"]],
        "step_debut": int(lignes["step"].min()),
        "step_fin": int(lignes["step"].max()),
        "montant_total": float(lignes["amount"].sum()),
        "description": description,
    }


def _fenetres_glissantes(t, colonne_groupe, fenetre, minimum, compter):
    """
    Parcourt les transactions de chaque groupe (ex. un même destinataire) dans l'ordre du temps
    et renvoie les fenêtres [début, fin] (fin = transaction courante, durée <= fenetre heures)
    où compter(fenêtre) >= minimum. Les fenêtres renvoyées ne se chevauchent pas.
    """
    # Filtre rapide : on ne garde que les groupes ayant assez de transactions au total
    taille = t.groupby(colonne_groupe)[colonne_groupe].transform("size")
    candidats = t[taille >= minimum]
    resultats = []
    for groupe, lignes in candidats.groupby(colonne_groupe, sort=False):
        steps = lignes["step"].values
        debut = 0
        for fin in range(len(lignes)):
            while steps[fin] - steps[debut] > fenetre:   # la fenêtre ne dépasse pas `fenetre` heures
                debut += 1
            fenetre_lignes = lignes.iloc[debut:fin + 1]
            if compter(fenetre_lignes) >= minimum:
                resultats.append((groupe, fenetre_lignes))
                debut = fin + 1                           # pas de chevauchement
    return resultats


# ---------------------------------------------------------------------------
# §6.4 Concentration des transferts / §7.4 C
# ---------------------------------------------------------------------------
def detecter_concentration(df, fenetre=24, min_sources=3, types=("TRANSFER",)):
    """Plusieurs comptes DIFFÉRENTS transfèrent vers un même bénéficiaire en moins de `fenetre` h."""
    t = _preparer(df, types)
    trouves = _fenetres_glissantes(t, "nameDest", fenetre, min_sources,
                                   lambda f: f["nameOrig"].nunique())
    return [_structure("Concentration", f, list(f["nameOrig"]) + [dest],
                       f"{f['nameOrig'].nunique()} comptes différents ont transféré vers {dest} "
                       f"en {f['step'].max() - f['step'].min()} h")
            for dest, f in trouves]


# ---------------------------------------------------------------------------
# §7.4 B Transferts successifs rapprochés
# ---------------------------------------------------------------------------
def detecter_transferts_rapproches(df, fenetre=1, min_transferts=3, types=("TRANSFER",)):
    """Un même compte effectue au moins `min_transferts` transferts en moins de `fenetre` h."""
    t = _preparer(df, types)
    trouves = _fenetres_glissantes(t, "nameOrig", fenetre, min_transferts, len)
    return [_structure("Transferts rapprochés", f, [orig] + list(f["nameDest"]),
                       f"{orig} a effectué {len(f)} transferts en {f['step'].max() - f['step'].min()} h")
            for orig, f in trouves]


# ---------------------------------------------------------------------------
# §6.4 Interactions répétitives
# ---------------------------------------------------------------------------
def detecter_relations_repetees(df, fenetre=24, min_transactions=3, types=TOUS_TYPES):
    """Un même couple émetteur -> destinataire échange au moins `min_transactions` fois en `fenetre` h."""
    t = _preparer(df, types)
    t["paire"] = t["nameOrig"] + " -> " + t["nameDest"]
    trouves = _fenetres_glissantes(t, "paire", fenetre, min_transactions, len)
    return [_structure("Relations répétées", f, [f["nameOrig"].iloc[0], f["nameDest"].iloc[0]],
                       f"{paire} : {len(f)} transactions en {f['step'].max() - f['step'].min()} h")
            for paire, f in trouves]


# ---------------------------------------------------------------------------
# §6.4 Redistribution des fonds / §7.4 C
# ---------------------------------------------------------------------------
def detecter_redistribution(df, fenetre=24, min_beneficiaires=3, types=("TRANSFER", "CASH_OUT")):
    """
    Un compte REÇOIT de l'argent, puis l'envoie à au moins `min_beneficiaires` comptes différents
    dans les `fenetre` heures qui suivent la réception.
    """
    t = _preparer(df, types)
    t["ordre"] = np.arange(len(t))
    relais = set(t["nameOrig"]) & set(t["nameDest"])          # comptes qui reçoivent ET envoient
    recus = t[t["nameDest"].isin(relais)]
    envois = t[t["nameOrig"].isin(relais)]
    envois_par_compte = {c: e for c, e in envois.groupby("nameOrig", sort=False)}

    resultats = []
    for compte, receptions in recus.groupby("nameDest", sort=False):
        e = envois_par_compte.get(compte)
        if e is None:
            continue
        dernier_ordre_utilise = -1
        for _, r in receptions.iterrows():
            if r["ordre"] <= dernier_ordre_utilise:
                continue
            suite = e[(e["ordre"] > r["ordre"]) & (e["step"] <= r["step"] + fenetre)]
            # on s'arrête dès que le seuil est atteint : la structure est datée de cet envoi
            vus, lignes = set(), []
            for _, s in suite.iterrows():
                vus.add(s["nameDest"]); lignes.append(s)
                if len(vus) >= min_beneficiaires:
                    break
            if len(vus) >= min_beneficiaires:
                f = pd.DataFrame([r] + lignes)
                resultats.append(_structure(
                    "Redistribution", f, [r["nameOrig"], compte] + [s["nameDest"] for s in lignes],
                    f"{compte} a reçu {r['amount']:,.2f} puis a envoyé vers {len(vus)} comptes "
                    f"en {f['step'].max() - r['step']} h"))
                dernier_ordre_utilise = lignes[-1]["ordre"]
    return resultats


# ---------------------------------------------------------------------------
# §6.4 Transferts circulaires et chaînes / §7.4 D
# ---------------------------------------------------------------------------
def _chemins_chronologiques(df, fenetre, types, profondeur_max):
    """
    Prépare la recherche de chemins RESPECTANT LE TEMPS : chaque transfert du chemin a lieu
    après le précédent, et le chemin entier tient dans `fenetre` heures.
    Seuls les comptes qui reçoivent ET envoient peuvent être au milieu d'un chemin.
    """
    t = _preparer(df, types)
    t["ordre"] = np.arange(len(t))
    relais = set(t["nameOrig"]) & set(t["nameDest"])
    utiles = t[t["nameOrig"].isin(relais) | t["nameDest"].isin(relais)]
    sortants = defaultdict(list)                                   # compte -> transferts sortants
    for ligne in utiles.itertuples(index=False):
        sortants[ligne.nameOrig].append(ligne)
    return utiles, sortants, relais


def detecter_cycles(df, fenetre=72, longueur_max=4, types=("TRANSFER", "CASH_OUT")):
    """Transferts formant un cycle chronologique A -> B -> ... -> A en moins de `fenetre` h."""
    utiles, sortants, relais = _chemins_chronologiques(df, fenetre, types, longueur_max)
    resultats, deja_vus = [], set()

    def explorer(chemin):
        dernier = chemin[-1]
        for suivant in sortants.get(dernier.nameDest, []):
            if suivant.ordre <= dernier.ordre or suivant.step - chemin[0].step > fenetre:
                continue
            if suivant.nameDest == chemin[0].nameOrig:              # retour au point de départ
                cle = frozenset(x.idTransaction for x in chemin + [suivant])
                if cle not in deja_vus:
                    deja_vus.add(cle)
                    f = pd.DataFrame(chemin + [suivant])
                    comptes = [x.nameOrig for x in chemin + [suivant]] + [chemin[0].nameOrig]
                    resultats.append(_structure("Transferts circulaires", f, comptes,
                                                "Cycle : " + " → ".join(comptes)))
            elif len(chemin) + 1 < longueur_max and suivant.nameDest not in {x.nameOrig for x in chemin}:
                explorer(chemin + [suivant])

    for depart in utiles[utiles["nameOrig"].isin(relais)].itertuples(index=False):
        explorer([depart])
    return resultats


def detecter_chaines(df, fenetre=24, longueur_min=3, longueur_max=6, types=("TRANSFER", "CASH_OUT")):
    """
    Succession chronologique d'au moins `longueur_min` transferts A -> B -> C -> D
    (chaque compte transmet l'argent au suivant) en moins de `fenetre` h.
    Seules les chaînes les plus longues sont gardées.
    """
    utiles, sortants, relais = _chemins_chronologiques(df, fenetre, types, longueur_max)
    resultats = []

    def explorer(chemin):
        prolonge = False
        if len(chemin) < longueur_max:
            for suivant in sortants.get(chemin[-1].nameDest, []):
                if (suivant.ordre > chemin[-1].ordre and suivant.step - chemin[0].step <= fenetre
                        and suivant.nameDest not in {x.nameOrig for x in chemin}):
                    explorer(chemin + [suivant])
                    prolonge = True
        if not prolonge and len(chemin) >= longueur_min:
            comptes = [x.nameOrig for x in chemin] + [chemin[-1].nameDest]
            resultats.append(_structure("Chaîne de transferts", pd.DataFrame(chemin), comptes,
                                        f"Chaîne de {len(chemin)} transferts : " + " → ".join(comptes)))

    # une chaîne commence par un transfert vers un compte relais
    for depart in utiles[utiles["nameDest"].isin(relais)].itertuples(index=False):
        explorer([depart])
    # ne garder que les chaînes qui ne sont pas incluses dans une chaîne plus longue
    ensembles = [set(s["transactions"]) for s in resultats]
    return [s for i, s in enumerate(resultats)
            if not any(i != j and ensembles[i] < ensembles[j] for j in range(len(resultats)))]


# ---------------------------------------------------------------------------
# §7.4 A Augmentation inhabituelle de l'activité  /  E Modification du comportement
# ---------------------------------------------------------------------------
def detecter_hausse_activite(df, facteur=3.0, min_transactions=5, types=TOUS_TYPES):
    """
    Un compte a, sur une journée, au moins `min_transactions` opérations (envois + réceptions)
    et au moins `facteur` fois sa moyenne quotidienne des jours PRÉCÉDENTS.
    """
    t = _preparer(df, types)
    t["jour"] = t["step"] // 24
    ev = pd.concat([t.assign(compte=t["nameOrig"]), t.assign(compte=t["nameDest"])])
    par_jour = ev.groupby(["compte", "jour"]).size().rename("nb").reset_index()
    par_jour = par_jour.sort_values(["compte", "jour"])
    par_jour["nb_avant"] = par_jour.groupby("compte")["nb"].cumsum() - par_jour["nb"]
    par_jour["premier_jour"] = par_jour.groupby("compte")["jour"].transform("min")
    jours_passes = par_jour["jour"] - par_jour["premier_jour"]
    par_jour["moyenne_avant"] = np.where(jours_passes > 0, par_jour["nb_avant"] / jours_passes.clip(lower=1), np.nan)
    hausses = par_jour[(par_jour["nb"] >= min_transactions)
                       & (par_jour["nb"] >= facteur * par_jour["moyenne_avant"])]

    # Récupérer les transactions de chaque hausse en une seule jointure (rapide)
    ev_hausses = ev.merge(hausses[["compte", "jour", "nb", "moyenne_avant"]], on=["compte", "jour"])
    resultats = []
    for (compte, jour), f in ev_hausses.groupby(["compte", "jour"], sort=False):
        f = f.drop_duplicates("idTransaction")
        resultats.append(_structure("Hausse d'activité", f, [compte],
                                    f"{compte} : {f['nb'].iloc[0]} opérations le jour {jour}, contre "
                                    f"{f['moyenne_avant'].iloc[0]:.1f} par jour en moyenne auparavant"))
    return resultats


def detecter_changement_montant(df, facteur=10.0, historique_min=3, types=("TRANSFER", "CASH_OUT")):
    """
    Un compte reçoit un montant au moins `facteur` fois supérieur à la moyenne de ce qu'il
    a reçu AUPARAVANT (au moins `historique_min` réceptions passées).
    """
    t = _preparer(df, types)
    g = t.groupby("nameDest")["amount"]
    nb_avant = g.cumcount()
    moyenne_avant = (g.cumsum() - t["amount"]) / nb_avant.replace(0, np.nan)
    choix = t[(nb_avant >= historique_min) & (t["amount"] >= facteur * moyenne_avant)]
    return [_structure("Changement de montant", choix.loc[[i]], [r.nameDest],
                       f"{r.nameDest} reçoit {r.amount:,.2f}, soit "
                       f"{r.amount / moyenne_avant[i]:.1f} fois sa moyenne passée")
            for i, r in zip(choix.index, choix.itertuples(index=False))]


# ---------------------------------------------------------------------------
DETECTEURS = {
    "Concentration": detecter_concentration,
    "Redistribution": detecter_redistribution,
    "Transferts circulaires": detecter_cycles,
    "Chaîne de transferts": detecter_chaines,
    "Relations répétées": detecter_relations_repetees,
    "Transferts rapprochés": detecter_transferts_rapproches,
    "Hausse d'activité": detecter_hausse_activite,
    "Changement de montant": detecter_changement_montant,
}


def detecter_tout(df):
    """Lance tous les détecteurs et renvoie un DataFrame de structures."""
    toutes = []
    for nom, detecteur in DETECTEURS.items():
        toutes += detecteur(df)
    return pd.DataFrame(toutes, columns=["structure", "comptes", "transactions", "step_debut",
                                         "step_fin", "montant_total", "description"])
