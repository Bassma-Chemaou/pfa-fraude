"""
explication.py – Niveaux de risque et explication des alertes en phrases.

Cahier des charges :
  F4 / §8.2  Indicateur de risque à la signification claire. Le score est un indicateur
             entre 0 et 1 qui sert à classer les transactions : ce n'est PAS une
             probabilité calibrée.
  §8.3       Niveaux de risque faible / modéré / élevé, avec des critères documentés
  F6 / §8.4  Principaux motifs de signalement (valeurs SHAP traduites en phrases)
"""
import math

VARIABLES_FINALES = [
    # transaction
    "est_transfert", "log_amount",
    # temporel
    "heure", "est_nuit", "activite_heure_prec", "dest_nb_recus_1h", "dest_nb_recus_24h",
    "dest_temps_depuis_dernier", "ratio_montant_moy_dest", "nb_transferts_meme_montant",
    # graphe
    "dest_nb_recus_avant", "dest_nouveau", "pagerank_dest_relatif",
]
GROUPES = {
    "est_transfert": "Transaction", "log_amount": "Transaction",
    "heure": "Temporel", "est_nuit": "Temporel", "activite_heure_prec": "Temporel",
    "dest_nb_recus_1h": "Temporel", "dest_nb_recus_24h": "Temporel",
    "dest_temps_depuis_dernier": "Temporel", "ratio_montant_moy_dest": "Temporel",
    "nb_transferts_meme_montant": "Temporel",
    "dest_nb_recus_avant": "Graphe", "dest_nouveau": "Graphe", "pagerank_dest_relatif": "Graphe",
}
# Variables qui décrivent toutes « le destinataire n'a pas d'historique » :
# elles sont regroupées en UNE seule phrase pour éviter les répétitions.
VARIABLES_HISTORIQUE_DEST = ["dest_nouveau", "dest_nb_recus_avant", "dest_temps_depuis_dernier",
                             "ratio_montant_moy_dest", "pagerank_dest_relatif"]


def niveau_risque(score, seuil_alerte, seuil_eleve):
    """
    Classifieur à seuils : score -> (niveau, statut proposé par le modèle).
    Le modèle ne confirme jamais une fraude : seule la décision de l'analyste le fait.
    """
    if score >= seuil_eleve:
        return "Élevé", "Suspecte"
    if score >= seuil_alerte:
        return "Modéré", "Suspecte"
    return "Faible", "Normale"


def _est_vide(v):
    return v is None or (isinstance(v, float) and math.isnan(v))


def _phrase(var, v, montant):
    if var == "nb_transferts_meme_montant":
        return ("Un transfert du même montant a eu lieu juste avant, dans la même heure "
                "(schéma transfert → retrait)") if v > 0 else "Aucun transfert du même montant juste avant"
    if var == "ratio_montant_moy_dest":
        return f"Montant égal à {v:,.1f} fois la moyenne habituellement reçue par le destinataire"
    if var == "dest_temps_depuis_dernier":
        return f"Destinataire inactif depuis {v:,.0f} h"
    if var == "heure":
        return f"Opération effectuée à {int(v)}h"
    if var == "est_nuit":
        return "Opération de nuit (0h–7h)" if v == 1 else "Opération en journée"
    if var == "activite_heure_prec":
        return f"Activité bancaire de l'heure précédente : {v:,.0f} transactions"
    if var == "log_amount":
        return f"Montant de l'opération : {montant:,.2f} DH"
    if var == "est_transfert":
        return "Opération de type TRANSFER" if v == 1 else "Opération de type CASH_OUT (retrait)"
    if var == "dest_nb_recus_avant":
        return f"Le destinataire a reçu {v:,.0f} transaction(s) auparavant"
    if var == "dest_nb_recus_1h":
        return f"{v:,.0f} réception(s) du destinataire dans la dernière heure"
    if var == "dest_nb_recus_24h":
        return f"{v:,.0f} réception(s) du destinataire dans les dernières 24 h"
    if var == "dest_nouveau":
        return "Destinataire jamais vu auparavant"
    if var == "pagerank_dest_relatif":
        return f"Centralité du destinataire dans le réseau (PageRank relatif) : {v:,.2f}"
    return f"{var} = {v}"


def expliquer(valeurs, contributions, montant, top=5):
    """
    valeurs       : dict {variable: valeur} pour UNE transaction
    contributions : dict {variable: valeur SHAP} (positif = pousse vers « suspect »)
    montant       : montant de la transaction (pour une phrase lisible)
    Retourne la liste des principaux motifs : [{"texte", "groupe", "poids_pct"}, ...]
    """
    sans_historique = valeurs.get("dest_nb_recus_avant", 0) == 0

    # 1. Regrouper les contributions par motif
    motifs = {}   # clé -> [contribution totale, groupe, texte]
    for var, c in contributions.items():
        if sans_historique and var in VARIABLES_HISTORIQUE_DEST:
            texte = ("Destinataire jamais vu auparavant (aucun historique de réception)"
                     if valeurs.get("dest_nouveau") == 1 else "Première réception du destinataire")
            cle, groupe = "historique_dest", "Graphe"
        else:
            v = valeurs[var]
            if _est_vide(v):
                continue
            cle, groupe, texte = var, GROUPES[var], _phrase(var, v, montant)
        if cle not in motifs:
            motifs[cle] = [0.0, groupe, texte]
        motifs[cle][0] += c

    # 2. Garder les motifs qui poussent vers « suspect », en pourcentage
    positifs = sorted((m for m in motifs.values() if m[0] > 0), key=lambda m: -m[0])
    total = sum(m[0] for m in positifs)
    # float(...) : convertit les nombres numpy en nombres Python (sinon impossible à écrire en JSON)
    return [{"texte": t, "groupe": g, "poids_pct": round(float(c / total * 100), 1)}
            for c, g, t in positifs[:top]] if total > 0 else []
