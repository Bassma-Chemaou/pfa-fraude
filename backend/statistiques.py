"""
statistiques.py – Tableau de bord et analyse temporelle.

Cahier des charges :
  §7.3   consulter l'évolution des transactions dans le temps, comparer différentes périodes,
         activité inhabituelle d'un compte, succession des opérations
  §10.1  indicateurs (le tableau de bord résume l'activité et les alertes)
"""
from backend.utilisateurs import ErreurMetier

GRANULARITES = {"heure": "substr(t.date_heure, 1, 13)", "jour": "substr(t.date_heure, 1, 10)"}


def tableau_de_bord(conn):
    un = lambda sql, *v: conn.execute(sql, v).fetchone()[0]
    analysees = un("SELECT COUNT(*) FROM transactions WHERE traitee = 1")
    suspectes = un("SELECT COUNT(*) FROM predictions WHERE statut_modele = 'Suspecte'")
    return {
        "transactions_analysees": analysees,
        "transactions_suspectes": suspectes,
        "taux_suspectes_pct": round(suspectes / analysees * 100, 3) if analysees else 0,
        "montant_suspect_total": un("SELECT COALESCE(SUM(t.montant), 0) FROM transactions t JOIN predictions p "
                                    "ON p.id_transaction = t.id WHERE p.statut_modele = 'Suspecte'"),
        "alertes_par_statut": dict(conn.execute("SELECT statut, COUNT(*) FROM alertes GROUP BY statut").fetchall()),
        "alertes_par_niveau": dict(conn.execute("SELECT niveau, COUNT(*) FROM alertes GROUP BY niveau").fetchall()),
        "alertes_en_attente": un("SELECT COUNT(*) FROM alertes WHERE statut IN ('Nouvelle', 'En cours d''analyse')"),
        "transactions_par_type": dict(conn.execute(
            "SELECT type, COUNT(*) FROM transactions WHERE traitee = 1 GROUP BY type").fetchall()),
        "notifications_envoyees": un("SELECT COUNT(*) FROM notifications"),
        "comptes_les_plus_alertes": [dict(r) for r in conn.execute(
            """SELECT t.compte_destinataire AS compte, COUNT(*) AS alertes, MAX(a.niveau) AS niveau
               FROM alertes a JOIN transactions t ON t.id = a.id_transaction
               GROUP BY t.compte_destinataire HAVING COUNT(*) > 1 ORDER BY alertes DESC LIMIT 10""")],
    }


def evaluation(conn):
    """
    Comparaison avec les étiquettes de PaySim (fraude_reelle) sur les transactions analysées.
    Réservé à l'évaluation du système : l'étiquette n'est jamais utilisée pour décider.
    """
    un = lambda sql: conn.execute(sql).fetchone()[0]
    fraudes = un("SELECT COUNT(*) FROM transactions WHERE traitee = 1 AND fraude_reelle = 1")
    detectees = un("SELECT COUNT(*) FROM transactions t JOIN predictions p ON p.id_transaction = t.id "
                   "WHERE t.fraude_reelle = 1 AND p.statut_modele = 'Suspecte'")
    fausses = un("SELECT COUNT(*) FROM transactions t JOIN predictions p ON p.id_transaction = t.id "
                 "WHERE t.fraude_reelle = 0 AND p.statut_modele = 'Suspecte'")
    decisions = dict(conn.execute(
        """SELECT a.statut || ' / ' || CASE t.fraude_reelle WHEN 1 THEN 'fraude réelle' ELSE 'normale' END, COUNT(*)
           FROM alertes a JOIN transactions t ON t.id = a.id_transaction
           WHERE a.statut IN ('Confirmée', 'Rejetée', 'Clôturée') GROUP BY 1""").fetchall())
    return {
        "fraudes_reelles": fraudes,
        "fraudes_detectees": detectees,
        "fraudes_manquees": fraudes - detectees,
        "fausses_alertes": fausses,
        "rappel_pct": round(detectees / fraudes * 100, 2) if fraudes else None,
        "precision_pct": round(detectees / (detectees + fausses) * 100, 2) if detectees + fausses else None,
        "decisions_des_analystes": decisions,
    }


def analyse_temporelle(conn, granularite="heure", compte=None, date_debut=None, date_fin=None):
    """Évolution des transactions, des montants et des transactions suspectes dans le temps."""
    if granularite not in GRANULARITES:
        raise ErreurMetier("Granularité possible : heure ou jour.")
    conditions, valeurs = ["t.traitee = 1"], []
    if compte:
        conditions.append("(t.compte_emetteur = ? OR t.compte_destinataire = ?)"); valeurs += [compte, compte]
    if date_debut:
        conditions.append("t.date_heure >= ?"); valeurs.append(date_debut)
    if date_fin:
        conditions.append("t.date_heure <= ?"); valeurs.append(date_fin)
    where = " AND ".join(conditions)
    periode = GRANULARITES[granularite]
    serie = [dict(r) for r in conn.execute(
        f"""SELECT {periode} AS periode, COUNT(*) AS transactions, SUM(t.montant) AS montant_total,
                   SUM(CASE WHEN p.statut_modele = 'Suspecte' THEN 1 ELSE 0 END) AS suspectes,
                   AVG(p.score) AS score_moyen
            FROM transactions t LEFT JOIN predictions p ON p.id_transaction = t.id
            WHERE {where} GROUP BY periode ORDER BY periode""", valeurs)]
    par_heure = [dict(r) for r in conn.execute(
        f"""SELECT CAST(substr(t.date_heure, 12, 2) AS INTEGER) AS heure, COUNT(*) AS transactions,
                   SUM(CASE WHEN p.statut_modele = 'Suspecte' THEN 1 ELSE 0 END) AS suspectes
            FROM transactions t LEFT JOIN predictions p ON p.id_transaction = t.id
            WHERE {where} GROUP BY heure ORDER BY heure""", valeurs)]
    for h in par_heure:
        h["taux_suspectes_pct"] = round(h["suspectes"] / h["transactions"] * 100, 3) if h["transactions"] else 0
    return {"granularite": granularite, "compte": compte, "serie": serie, "par_heure_de_la_journee": par_heure}
