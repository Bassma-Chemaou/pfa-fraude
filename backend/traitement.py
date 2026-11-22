"""
traitement.py – Analyse des transactions d'une heure (step), création des alertes et
notification du client.

Cahier des charges :
  scénario 2  transaction soumise -> résultat de détection
  scénario 5  génération d'une alerte et notification à l'interface
  §8.2        combinaison des informations (règle documentée) :
                - le SCORE DU MODÈLE crée les alertes sur les transactions ;
                - les STRUCTURES du graphe qui contiennent la transaction sont jointes à son
                  alerte comme contexte (elles ne créent pas d'alerte seules : dans PaySim,
                  elles ont un taux de fraude trop faible, voir étape 5) ;
                - une ALERTE DE GROUPE n'est créée que pour les structures à plusieurs
                  transactions qui font circuler l'argent : cycles, chaînes, redistribution.
  §8.4        alertes sur une transaction ou sur un groupe de transactions
  §8.5        une alerte commence au statut « Nouvelle » ; son historique est conservé
  §8.6        notification simulée au client, message prudent, coordonnées fictives
"""
import json
from collections import defaultdict

from backend.base import maintenant
from backend.outils import RANG_NIVEAU

RANG = RANG_NIVEAU   # compatibilité
STRUCTURES_ALERTE_GROUPE = ("Transferts circulaires", "Chaîne de transferts", "Redistribution")


def lire_parametres(conn):
    p = {l["cle"]: l["valeur"] for l in conn.execute("SELECT cle, valeur FROM parametres")}
    return float(p["seuil_alerte"]), float(p["seuil_eleve"]), p["niveau_notification_client"]


def message_client(montant, date_heure):
    """Message prudent : il signale une opération inhabituelle, il n'affirme jamais une fraude."""
    return (f"Bonjour, une opération inhabituelle de {montant:,.2f} DH a été effectuée depuis votre compte "
            f"le {date_heure.replace('T', ' à ')}. Si vous êtes à l'origine de cette opération, aucune action "
            "n'est nécessaire. Sinon, contactez rapidement votre conseiller. Ceci est un message de test.")


def creer_alerte(conn, niveau, motifs, comptes, id_transaction=None, id_structure=None, commentaire=None):
    cur = conn.execute(
        "INSERT INTO alertes (date_creation, id_transaction, id_structure, niveau, motifs, comptes) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (maintenant(), id_transaction, id_structure, niveau,
         json.dumps(motifs or [], ensure_ascii=False), json.dumps(comptes, ensure_ascii=False)))
    conn.execute("INSERT INTO historique_alertes (id_alerte, utilisateur, action, nouveau_statut, commentaire, date) "
                 "VALUES (?, 'système', 'Création', 'Nouvelle', ?, ?)", (cur.lastrowid, commentaire, maintenant()))
    return cur.lastrowid


def notifier_client(conn, id_alerte, compte, montant, date_heure):
    client = conn.execute("SELECT email_client FROM comptes WHERE id_compte = ?", (compte,)).fetchone()
    if client is None:
        return None
    conn.execute("INSERT INTO notifications (id_alerte, canal, destinataire, message, statut_envoi, date) "
                 "VALUES (?, 'Courriel', ?, ?, 'Simulé (non envoyé)', ?)",
                 (id_alerte, client["email_client"], message_client(montant, date_heure), maintenant()))
    conn.execute("INSERT INTO historique_alertes (id_alerte, utilisateur, action, commentaire, date) "
                 "VALUES (?, 'système', 'Notification du client', ?, ?)",
                 (id_alerte, f"Courriel simulé envoyé à {client['email_client']}", maintenant()))
    return client["email_client"]


def analyser_step(conn, moteur, step):
    """
    Analyse toutes les transactions non encore traitées d'une heure donnée.
    Renvoie (nombre de transactions analysées, liste des alertes créées sous forme résumée).
    """
    lignes = conn.execute("SELECT id, type, montant, compte_emetteur, compte_destinataire, date_heure "
                          "FROM transactions WHERE step = ? AND traitee = 0", (step,)).fetchall()
    if not lignes:
        return 0, []
    ids = [l["id"] for l in lignes]
    seuil_alerte, seuil_eleve, niveau_notification = lire_parametres(conn)

    # variables des transactions importées (s'il y en a) ; jointure sur l'heure plutôt qu'une liste
    # d'identifiants (SQLite limite le nombre de valeurs dans une requête)
    supp = {r["id_transaction"]: json.loads(r["valeurs"]) for r in conn.execute(
        "SELECT v.id_transaction, v.valeurs FROM variables_transactions v "
        "JOIN transactions t ON t.id = v.id_transaction WHERE t.step = ? AND t.traitee = 0", (step,))}
    resultats = moteur.analyser(ids, seuil_alerte, seuil_eleve, variables_supplementaires=supp)
    date = maintenant()

    conn.executemany(
        "INSERT OR REPLACE INTO predictions (id_transaction, score, niveau, statut_modele, motifs, version_modele, date) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(l["id"], r["score"], r["niveau"], r["statut"],
          json.dumps(r["motifs"], ensure_ascii=False) if r["motifs"] else None, r["version"], date)
         for l in lignes for r in [resultats[l["id"]]]])
    conn.execute("UPDATE transactions SET traitee = 1 WHERE step = ? AND traitee = 0", (step,))

    # Structures détectées à cette heure : contexte des alertes, ou alertes de groupe
    structures = conn.execute("SELECT * FROM structures WHERE step_fin = ?", (step,)).fetchall()
    contexte = defaultdict(list)                 # id de transaction -> descriptions de structures
    for s in structures:
        for id_tx in json.loads(s["transactions"]):
            contexte[id_tx].append({"texte": s["description"], "groupe": "Structure", "poids_pct": None,
                                    "id_structure": s["id"]})

    alertes = []
    for l in lignes:
        r = resultats[l["id"]]
        if r["statut"] != "Suspecte":
            continue
        motifs = (r["motifs"] or []) + contexte.get(l["id"], [])
        id_alerte = creer_alerte(conn, r["niveau"], motifs, [l["compte_emetteur"], l["compte_destinataire"]],
                                 id_transaction=l["id"],
                                 commentaire=f"Alerte générée automatiquement (indicateur de risque {r['score']:.3f})")
        notifie = None
        if RANG_NIVEAU[r["niveau"]] >= RANG_NIVEAU[niveau_notification]:
            notifie = notifier_client(conn, id_alerte, l["compte_emetteur"], l["montant"], l["date_heure"])
        alertes.append({"id": id_alerte, "id_transaction": l["id"], "niveau": r["niveau"], "score": r["score"],
                        "type": l["type"], "montant": l["montant"], "date_heure": l["date_heure"],
                        "comptes": [l["compte_emetteur"], l["compte_destinataire"]],
                        "motif_principal": (r["motifs"] or [{}])[0].get("texte"), "client_notifie": notifie})

    # Alertes sur un GROUPE de transactions
    for s in structures:
        if s["type"] not in STRUCTURES_ALERTE_GROUPE:
            continue
        comptes = json.loads(s["comptes"])
        motifs = [{"texte": s["description"], "groupe": "Structure", "poids_pct": 100.0, "id_structure": s["id"]}]
        id_alerte = creer_alerte(conn, "Modéré", motifs, comptes, id_structure=s["id"],
                                 commentaire=f"Structure détectée : {s['type']}")
        alertes.append({"id": id_alerte, "id_structure": s["id"], "niveau": "Modéré", "type": s["type"],
                        "montant": s["montant_total"], "date_heure": lignes[-1]["date_heure"],
                        "comptes": comptes, "motif_principal": s["description"]})
    conn.commit()
    return len(lignes), alertes


def reinitialiser_analyses(conn):
    """Efface toutes les analyses (prédictions, alertes, notifications, partages) pour tout rejouer."""
    for table in ["destinataires_partage", "partages", "notifications", "historique_alertes", "alertes", "predictions"]:
        conn.execute(f"DELETE FROM {table}")
    conn.execute("UPDATE transactions SET traitee = 0")
    conn.commit()
