"""
transactions.py – Consultation des transactions, des comptes et du graphe transactionnel.

Cahier des charges :
  §5.2  consulter les transactions ; rechercher, filtrer et trier selon des critères pertinents
  §6.5  visualiser les comptes et leurs relations, consulter les informations associées
        à un compte ou à une transaction, identifier visuellement les comptes et transferts
        concernés par une alerte
  §7.3  succession des opérations d'un compte (chronologie)

Seules les transactions DÉJÀ ANALYSÉES (traitee = 1) sont visibles : la simulation représente
le « présent » de la banque, les transactions suivantes ne sont pas encore arrivées.
"""
import json

from backend.outils import RANG_NIVEAU, ligne_json, pagination
from backend.utilisateurs import ErreurMetier

COLONNES_TRI = {"date": "t.step", "montant": "t.montant", "score": "p.score", "type": "t.type"}
SELECT_TX = """SELECT t.*, p.score, p.niveau, p.statut_modele, p.version_modele
               FROM transactions t LEFT JOIN predictions p ON p.id_transaction = t.id"""


def rechercher(conn, compte=None, type_operation=None, niveau=None, suspectes=False,
               montant_min=None, montant_max=None, date_debut=None, date_fin=None,
               tri="date", ordre="desc", page=1, taille=50):
    conditions, valeurs = ["t.traitee = 1"], []
    if compte:
        conditions.append("(t.compte_emetteur = ? OR t.compte_destinataire = ?)"); valeurs += [compte, compte]
    if type_operation:
        conditions.append("t.type = ?"); valeurs.append(type_operation)
    if niveau:
        conditions.append("p.niveau = ?"); valeurs.append(niveau)
    if suspectes:
        conditions.append("p.statut_modele = 'Suspecte'")
    if montant_min is not None:
        conditions.append("t.montant >= ?"); valeurs.append(montant_min)
    if montant_max is not None:
        conditions.append("t.montant <= ?"); valeurs.append(montant_max)
    if date_debut:
        conditions.append("t.date_heure >= ?"); valeurs.append(date_debut)
    if date_fin:
        conditions.append("t.date_heure <= ?"); valeurs.append(date_fin)
    if tri not in COLONNES_TRI:
        raise ErreurMetier(f"Tri possible : {', '.join(COLONNES_TRI)}")
    sens = "ASC" if ordre == "asc" else "DESC"
    where = " AND ".join(conditions)
    total = conn.execute(f"SELECT COUNT(*) FROM transactions t LEFT JOIN predictions p "
                         f"ON p.id_transaction = t.id WHERE {where}", valeurs).fetchone()[0]
    taille, decalage = pagination(page, taille)
    lignes = conn.execute(f"{SELECT_TX} WHERE {where} ORDER BY {COLONNES_TRI[tri]} {sens}, t.id {sens} "
                          f"LIMIT ? OFFSET ?", valeurs + [taille, decalage]).fetchall()
    return {"total": total, "page": page, "taille": taille, "transactions": [dict(l) for l in lignes]}


def detail_transaction(conn, id_transaction, fenetre=24):
    """Détails + résultat du modèle + alertes + structures + chronologie des comptes concernés."""
    t = conn.execute(f"{SELECT_TX} WHERE t.id = ? AND t.traitee = 1", (id_transaction,)).fetchone()
    if t is None:
        raise ErreurMetier("Transaction introuvable ou pas encore analysée.")
    d = dict(t)
    p = conn.execute("SELECT motifs FROM predictions WHERE id_transaction = ?", (id_transaction,)).fetchone()
    d["motifs"] = json.loads(p["motifs"]) if p and p["motifs"] else []
    d["alertes"] = [dict(a) for a in conn.execute(
        "SELECT id, niveau, statut FROM alertes WHERE id_transaction = ?", (id_transaction,))]
    d["structures"] = [ligne_json(s, "comptes", "transactions") for s in conn.execute(
        "SELECT * FROM structures WHERE transactions LIKE ?", (f"%{id_transaction}%",))
        if id_transaction in json.loads(s["transactions"])]
    # Chronologie : opérations des deux comptes autour de la transaction (déjà analysées)
    d["chronologie"] = [dict(l) for l in conn.execute(
        f"""{SELECT_TX} WHERE t.traitee = 1 AND t.step BETWEEN ? AND ?
            AND (t.compte_emetteur IN (?, ?) OR t.compte_destinataire IN (?, ?))
            ORDER BY t.step, t.id LIMIT 200""",
        (d["step"] - fenetre, d["step"] + fenetre, d["compte_emetteur"], d["compte_destinataire"],
         d["compte_emetteur"], d["compte_destinataire"]))]
    return d


def profil_compte(conn, id_compte):
    c = conn.execute("SELECT * FROM comptes WHERE id_compte = ?", (id_compte,)).fetchone()
    if c is None:
        raise ErreurMetier("Compte introuvable.")
    stats = lambda colonne: dict(conn.execute(
        f"""SELECT COUNT(*) AS nombre, COALESCE(SUM(montant), 0) AS montant_total,
                   COALESCE(AVG(montant), 0) AS montant_moyen, COALESCE(MAX(montant), 0) AS montant_max,
                   COUNT(DISTINCT {'compte_destinataire' if colonne == 'compte_emetteur' else 'compte_emetteur'}) AS partenaires
            FROM transactions WHERE traitee = 1 AND {colonne} = ?""", (id_compte,)).fetchone())
    return {
        "compte": dict(c),
        "envois": stats("compte_emetteur"),
        "receptions": stats("compte_destinataire"),
        "alertes": [ligne_json(a, "comptes") for a in conn.execute(
            "SELECT id, niveau, statut, date_creation, comptes FROM alertes WHERE comptes LIKE ? ORDER BY id DESC",
            (f'%"{id_compte}"%',))],
        "dernieres_transactions": rechercher(conn, compte=id_compte, taille=20)["transactions"],
    }


def graphe(conn, id_compte, profondeur=1, max_aretes=150):
    """
    Graphe autour d'un compte (§6.5) : nœuds = comptes, arêtes = transactions analysées.
    profondeur 1 : les partenaires directs ; profondeur 2 : aussi les partenaires des partenaires.
    Chaque nœud reçoit le niveau de risque le plus élevé des transactions qui le concernent.
    """
    if conn.execute("SELECT 1 FROM comptes WHERE id_compte = ?", (id_compte,)).fetchone() is None:
        raise ErreurMetier("Compte introuvable.")
    aretes, a_explorer, vus = {}, [id_compte], {id_compte}
    for _ in range(max(1, min(int(profondeur), 2))):
        suivants = []
        for compte in a_explorer:
            for l in conn.execute(
                    f"""{SELECT_TX} WHERE t.traitee = 1 AND (t.compte_emetteur = ? OR t.compte_destinataire = ?)
                        ORDER BY t.step DESC LIMIT ?""", (compte, compte, max_aretes)):
                if len(aretes) >= max_aretes:
                    break
                aretes[l["id"]] = l
                for voisin in (l["compte_emetteur"], l["compte_destinataire"]):
                    if voisin not in vus:
                        vus.add(voisin); suivants.append(voisin)
        a_explorer = suivants

    alertes_par_tx = {r["id_transaction"]: r["id"] for r in conn.execute(
        f"SELECT id, id_transaction FROM alertes WHERE id_transaction IN ({','.join('?' * len(aretes))})",
        list(aretes))} if aretes else {}
    noeuds = {}
    for l in aretes.values():
        niv = l["niveau"] or "Faible"
        for compte, role in ((l["compte_emetteur"], "envoi"), (l["compte_destinataire"], "reception")):
            n = noeuds.setdefault(compte, {"id": compte, "niveau": "Faible", "nb_transactions": 0,
                                           "central": compte == id_compte})
            n["nb_transactions"] += 1
            if RANG_NIVEAU[niv] > RANG_NIVEAU[n["niveau"]]:
                n["niveau"] = niv
    return {
        "compte_central": id_compte,
        "noeuds": list(noeuds.values()),
        "aretes": [{"id": l["id"], "source": l["compte_emetteur"], "cible": l["compte_destinataire"],
                    "montant": l["montant"], "date_heure": l["date_heure"], "type": l["type"],
                    "niveau": l["niveau"] or "Faible", "id_alerte": alertes_par_tx.get(l["id"])}
                   for l in aretes.values()],
    }
