"""
variables.py – Variables temporelles et variables de graphe.

Cahier des charges :
  §6    Graphe transactionnel G = (V, E) : comptes = nœuds, transactions = arêtes
  §7    Analyse temporelle : fréquence, temps entre opérations, nouvelles relations,
        succession des transferts, changements d'activité ; succession de graphes G(t)
  §11.4 Les variables d'une transaction n'utilisent QUE les transactions passées

Toutes les variables sont calculées sur le fichier complet (tous les types d'opérations),
trié dans l'ordre chronologique.
"""
import numpy as np
import pandas as pd
import scipy.sparse as sp

VARIABLES_TEMPORELLES = [
    "heure", "est_nuit", "activite_heure_prec", "orig_nb_envois_avant",
    "dest_nb_recus_1h", "dest_nb_recus_24h", "dest_temps_depuis_dernier",
    "ratio_montant_moy_dest", "nb_transferts_meme_montant",
]
VARIABLES_GRAPHE = [
    "dest_nb_recus_avant", "dest_nb_envois_avant", "orig_nb_recus_avant",
    "dest_nouveau", "dest_fraudes_connues", "pagerank_dest", "pagerank_orig",
]


# ---------------------------------------------------------------------------
def _pagerank(src, dst, n, alpha=0.85, iterations=30):
    """
    PageRank sur le graphe orienté src -> dst (n nœuds).
    Retourne (pagerank x n, valeur x n d'un compte sans aucune réception).
    Avec la multiplication par n, 1 correspond à un compte « moyen ».
    """
    if len(src) == 0:
        return np.ones(n), 1.0
    A = sp.csr_matrix((np.ones(len(src), dtype=np.float32), (dst, src)), shape=(n, n))
    deg_sortant = np.bincount(src, minlength=n).astype(np.float64)
    pr = np.full(n, 1.0 / n)
    for _ in range(iterations):
        contrib = np.divide(pr, deg_sortant, out=np.zeros(n), where=deg_sortant > 0)
        pendants = pr[deg_sortant == 0].sum()          # comptes qui n'envoient rien
        pr = (1 - alpha) / n + alpha * (A @ contrib + pendants / n)
    base = (1 - alpha) + alpha * pendants
    return pr * n, base


def _nb_avant(codes_evt, ordres_evt, n_tx):
    """Prépare une fonction : nombre d'événements d'un compte AVANT une position donnée."""
    cles = np.sort(codes_evt * n_tx + ordres_evt)

    def compter(code, ordre):
        return (np.searchsorted(cles, code * n_tx + ordre, side="left")
                - np.searchsorted(cles, code * n_tx, side="left"))
    return compter


# ---------------------------------------------------------------------------
def calculer_variables(df, avec_pagerank=True):
    """
    df : transactions brutes (tous types) avec la colonne idTransaction.
    Retourne une copie triée chronologiquement, avec les variables ajoutées.
    """
    df = df.copy()
    df["type"] = df["type"].astype(str)
    df = df.sort_values(["step", "idTransaction"], kind="stable").reset_index(drop=True)
    n_tx = len(df)
    df["ordre"] = np.arange(n_tx, dtype="int64")

    # Chaque compte reçoit un numéro (le même qu'il soit émetteur ou destinataire)
    codes, comptes = pd.factorize(pd.concat([df["nameOrig"], df["nameDest"]], ignore_index=True))
    df["code_orig"] = codes[:n_tx].astype("int64")
    df["code_dest"] = codes[n_tx:].astype("int64")
    n_comptes = len(comptes)

    # ---- Transaction ----
    df["est_transfert"] = (df["type"] == "TRANSFER").astype("int8")
    df["log_amount"] = np.log1p(df["amount"])

    # ---- Temporel : moment de l'opération ----
    df["heure"] = (df["step"] % 24).astype("int8")
    df["est_nuit"] = (df["heure"] <= 7).astype("int8")
    activite = df.groupby("step").size()
    df["activite_heure_prec"] = (df["step"] - 1).map(activite).fillna(0).astype("float32")

    # ---- Historique des réceptions de chaque destinataire ----
    # Tableau des réceptions trié par destinataire ; df étant déjà chronologique,
    # les réceptions d'un même compte restent dans l'ordre du temps.
    r = df[["code_dest", "step", "amount", "isFraud"]].sort_values("code_dest", kind="stable")
    cle = r["code_dest"].values * 10000 + r["step"].values      # 10000 > nombre de steps
    pos = np.arange(len(r))
    debut = np.searchsorted(cle, r["code_dest"].values * 10000, side="left")  # 1re réception

    nb_avant = pos - debut                                                 # réceptions passées
    nb_1h = pos - np.searchsorted(cle, cle - 2, side="right")              # steps >= step-1
    nb_24h = pos - np.searchsorted(cle, cle - 25, side="right")            # steps >= step-24

    cumul_montants = np.concatenate([[0.0], np.cumsum(r["amount"].values)])
    moy_avant = np.where(nb_avant > 0,
                         (cumul_montants[pos] - cumul_montants[debut]) / np.maximum(nb_avant, 1),
                         np.nan)
    with np.errstate(divide="ignore", invalid="ignore"):
        ratio = r["amount"].values / moy_avant
    ratio[~np.isfinite(ratio)] = np.nan                                    # pas de valeur infinie

    steps_r = r["step"].values
    step_prec = np.where(nb_avant > 0, steps_r[np.maximum(pos - 1, 0)], np.nan)

    # Fraudes déjà CONFIRMÉES chez ce destinataire : connues 24 h après (délai d'investigation)
    cumul_fraudes = np.concatenate([[0], np.cumsum(r["isFraud"].values)])
    p24 = np.searchsorted(cle, cle - 24, side="right")                     # steps <= step-24
    fraudes_connues = cumul_fraudes[np.maximum(p24, debut)] - cumul_fraudes[debut]

    df.loc[r.index, "dest_nb_recus_avant"] = nb_avant
    df.loc[r.index, "dest_nb_recus_1h"] = nb_1h
    df.loc[r.index, "dest_nb_recus_24h"] = nb_24h
    df.loc[r.index, "dest_temps_depuis_dernier"] = steps_r - step_prec
    df.loc[r.index, "ratio_montant_moy_dest"] = ratio
    df.loc[r.index, "dest_fraudes_connues"] = fraudes_connues
    del r, cle, pos, debut, cumul_montants, cumul_fraudes

    # ---- Graphe : envois / réceptions passés de chaque compte ----
    envois = _nb_avant(df["code_orig"].values, df["ordre"].values, n_tx)
    receptions = _nb_avant(df["code_dest"].values, df["ordre"].values, n_tx)
    df["orig_nb_envois_avant"] = envois(df["code_orig"].values, df["ordre"].values)
    df["dest_nb_envois_avant"] = envois(df["code_dest"].values, df["ordre"].values)
    df["orig_nb_recus_avant"] = receptions(df["code_orig"].values, df["ordre"].values)
    df["dest_nouveau"] = ((df["dest_nb_recus_avant"] == 0)
                          & (df["dest_nb_envois_avant"] == 0)).astype("int8")

    # ---- Temporel : motif « transfert puis retrait » ----
    # Nombre de TRANSFER du même montant, dans la même heure, AVANT cette opération
    est_tr = (df["type"] == "TRANSFER").astype("int32")
    df["nb_transferts_meme_montant"] = (est_tr.groupby([df["step"], df["amount"]], sort=False).cumsum()
                                        - est_tr)

    # ---- Graphe : PageRank quotidien G(t), calculé sur les jours PRÉCÉDENTS ----
    df["pagerank_dest"] = 1.0
    df["pagerank_orig"] = 1.0
    df["pagerank_dest_relatif"] = 1.0
    if avec_pagerank:
        jour = df["step"].values // 24
        src, dst, steps = df["code_orig"].values, df["code_dest"].values, df["step"].values
        pr_dest = np.ones(n_tx, dtype=np.float32)
        pr_orig = np.ones(n_tx, dtype=np.float32)
        pr_rel = np.ones(n_tx, dtype=np.float32)
        for d in np.unique(jour):
            passe = steps < d * 24                       # uniquement les jours précédents
            pr, base = _pagerank(src[passe], dst[passe], n_comptes)
            ici = jour == d
            pr_dest[ici] = pr[dst[ici]]
            pr_orig[ici] = pr[src[ici]]
            pr_rel[ici] = pr[dst[ici]] / base            # 1 = compte sans aucune réception
        df["pagerank_dest"] = pr_dest
        df["pagerank_orig"] = pr_orig
        df["pagerank_dest_relatif"] = pr_rel

    return df
