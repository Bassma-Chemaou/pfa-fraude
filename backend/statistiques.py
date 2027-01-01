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
        "reponses_clients": dict(conn.execute("SELECT reponse, COUNT(*) FROM reponses_client GROUP BY reponse").fetchall()),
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


TYPES_OPERATION = ("TRANSFER", "CASH_OUT", "CASH_IN", "PAYMENT", "DEBIT")


def comptes_actifs(conn, limite=8):
    """
    Comptes avec le plus d'opérations analysées (boutons de choix rapide). Dans PaySim, 99,85 % des
    émetteurs ne font qu'une opération : courbe de solde et graphe ne sont parlants que pour ces comptes.
    Les marchands (M...) sont exclus : ils n'ont pas de solde dans PaySim.
    """
    return [dict(r) for r in conn.execute(
        """SELECT compte, COUNT(*) AS operations FROM (
               SELECT compte_emetteur AS compte FROM transactions WHERE traitee = 1
               UNION ALL SELECT compte_destinataire FROM transactions WHERE traitee = 1
                      AND compte_destinataire NOT LIKE 'M%')
           GROUP BY compte ORDER BY operations DESC LIMIT ?""", (limite,))]


def analyse_temporelle(conn, granularite="heure", compte=None, date_debut=None, date_fin=None, type_operation=None):
    """
    Une seule courbe dans le temps, par heure ou par jour.
      - tous les comptes : montant total échangé, nombre de transactions et de suspectes par période ;
      - un compte choisi : en plus, l'évolution de SON SOLDE, transaction par transaction
        (solde après l'opération, côté émetteur ou côté destinataire), avec les opérations suspectes.
    Seules les transactions déjà analysées par la plateforme sont prises en compte.
    """
    if granularite not in GRANULARITES:
        raise ErreurMetier("Granularité possible : heure ou jour.")
    if type_operation and type_operation not in TYPES_OPERATION:
        raise ErreurMetier(f"Type d'opération inconnu. Types possibles : {', '.join(TYPES_OPERATION)}")
    conditions, valeurs = ["t.traitee = 1"], []
    if compte:
        conditions.append("(t.compte_emetteur = ? OR t.compte_destinataire = ?)"); valeurs += [compte, compte]
    if type_operation:
        conditions.append("t.type = ?"); valeurs.append(type_operation)
    if date_debut:
        conditions.append("t.date_heure >= ?"); valeurs.append(date_debut)
    if date_fin:
        conditions.append("t.date_heure <= ?"); valeurs.append(date_fin)
    where = " AND ".join(conditions)
    periode = GRANULARITES[granularite]
    serie = [dict(r) for r in conn.execute(
        f"""SELECT {periode} AS periode, COUNT(*) AS transactions, SUM(t.montant) AS montant_total,
                   SUM(CASE WHEN p.statut_modele = 'Suspecte' THEN 1 ELSE 0 END) AS suspectes,
                   SUM(CASE WHEN p.statut_modele = 'Suspecte' THEN t.montant ELSE 0 END) AS montant_suspect,
                   AVG(p.score) AS score_moyen
            FROM transactions t LEFT JOIN predictions p ON p.id_transaction = t.id
            WHERE {where} GROUP BY periode ORDER BY periode""", valeurs)]
    resultat = {"granularite": granularite, "compte": compte, "type": type_operation, "serie": serie,
                "periode_disponible": dict(conn.execute(
                    "SELECT MIN(date_heure) AS debut, MAX(date_heure) AS fin FROM transactions WHERE traitee = 1").fetchone())}
    resultat["comptes_actifs"] = comptes_actifs(conn)
    if compte:
        operations = [dict(r) for r in conn.execute(
            f"""SELECT t.id, t.date_heure, t.type, t.montant, t.compte_emetteur, t.compte_destinataire,
                       CASE WHEN t.compte_emetteur = ? THEN 'Envoi' ELSE 'Réception' END AS sens,
                       CASE WHEN t.compte_emetteur = ? THEN t.solde_avant_emetteur ELSE t.solde_avant_dest END AS solde_avant,
                       CASE WHEN t.compte_emetteur = ? THEN t.solde_apres_emetteur ELSE t.solde_apres_dest END AS solde_apres,
                       p.score, p.niveau, COALESCE(p.statut_modele = 'Suspecte', 0) AS suspecte
                FROM transactions t LEFT JOIN predictions p ON p.id_transaction = t.id
                WHERE {where} ORDER BY t.step, t.id""", [compte, compte, compte] + valeurs)]
        for o in operations:
            o["suspecte"] = bool(o["suspecte"])
        resultat["operations_du_compte"] = operations
    return resultat
