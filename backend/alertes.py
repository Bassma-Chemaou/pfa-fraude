"""
alertes.py – Consultation et traitement des alertes, partage entre employés.

Cahier des charges :
  §8.4  consulter les alertes, les comptes concernés, les motifs de signalement
  §8.5  statuts : Nouvelle, En cours d'analyse, Confirmée, Rejetée, Clôturée ;
        changer le statut, ajouter un commentaire, consulter l'historique des actions
  Demande de l'encadrante : partager une fraude en temps réel avec des collègues
  (choix des destinataires et du type de fraude, confirmation, accusé de réception)
  Espace client : le titulaire du compte émetteur voit ses opérations signalées et répond
  « c'est moi » (Reconnue) ou « ce n'est pas moi » (Contestée). Sa réponse est ajoutée à
  l'historique et affichée à l'analyste, mais NE CHANGE PAS le statut de l'alerte : un
  fraudeur qui aurait pris le contrôle du compte pourrait répondre « c'est moi ».
"""
import json

from backend.base import maintenant, journaliser
from backend.outils import date_heure, ligne_json, pagination
from backend.utilisateurs import ErreurMetier

# Transitions de statut autorisées (le cycle de vie d'une alerte)
TRANSITIONS = {
    "Nouvelle": ("En cours d'analyse", "Confirmée", "Rejetée"),
    "En cours d'analyse": ("Confirmée", "Rejetée"),
    "Confirmée": ("Clôturée",),
    "Rejetée": ("Clôturée",),
    "Clôturée": (),
}
STATUTS_AVEC_JUSTIFICATION = ("Confirmée", "Rejetée")      # décision : un commentaire est obligatoire

TYPES_FRAUDE = ("Usurpation de compte", "Fraude au virement", "Compte mule", "Blanchiment",
                "Fraude à la carte", "Autre")

ORDRE_NIVEAU = "CASE a.niveau WHEN 'Élevé' THEN 0 WHEN 'Modéré' THEN 1 ELSE 2 END"


def _alerte_resume(l):
    a = ligne_json(l, "motifs", "comptes")
    step = a.pop("step_ref", None)
    a["date_heure"] = a.get("date_heure") or (date_heure(step) if step else None)
    return a


def lister_alertes(conn, statut=None, niveau=None, compte=None, date_debut=None, date_fin=None,
                   page=1, taille=50):
    """Liste filtrée, triée par niveau (Élevé d'abord) puis de la plus récente à la plus ancienne."""
    conditions, valeurs = [], []
    if statut:
        conditions.append("a.statut = ?"); valeurs.append(statut)
    if niveau:
        conditions.append("a.niveau = ?"); valeurs.append(niveau)
    if compte:
        conditions.append("a.comptes LIKE ?"); valeurs.append(f'%"{compte}"%')
    if date_debut:
        conditions.append("COALESCE(t.date_heure, '') >= ?"); valeurs.append(date_debut)
    if date_fin:
        conditions.append("COALESCE(t.date_heure, '') <= ?"); valeurs.append(date_fin)
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    jointures = ("FROM alertes a LEFT JOIN transactions t ON t.id = a.id_transaction "
                 "LEFT JOIN predictions p ON p.id_transaction = a.id_transaction "
                 "LEFT JOIN structures s ON s.id = a.id_structure")
    total = conn.execute(f"SELECT COUNT(*) {jointures} {where}", valeurs).fetchone()[0]
    taille, decalage = pagination(page, taille)
    lignes = conn.execute(
        f"""SELECT a.*, t.date_heure, t.type, t.montant, p.score, s.type AS type_structure,
                   COALESCE(t.step, s.step_fin) AS step_ref
            {jointures} {where}
            ORDER BY {ORDRE_NIVEAU}, COALESCE(t.step, s.step_fin) DESC, a.id DESC LIMIT ? OFFSET ?""",
        valeurs + [taille, decalage]).fetchall()
    return {"total": total, "page": page, "taille": taille, "alertes": [_alerte_resume(l) for l in lignes]}


def detail_alerte(conn, id_alerte):
    l = conn.execute("SELECT * FROM alertes WHERE id = ?", (id_alerte,)).fetchone()
    if l is None:
        raise ErreurMetier("Alerte introuvable.")
    a = ligne_json(l, "motifs", "comptes")
    a["motifs_modele"] = [m for m in a["motifs"] if m.get("groupe") != "Structure"]
    a["structures_liees"] = [m for m in a["motifs"] if m.get("groupe") == "Structure"]
    if a["id_transaction"]:
        t = conn.execute("SELECT * FROM transactions WHERE id = ?", (a["id_transaction"],)).fetchone()
        p = conn.execute("SELECT * FROM predictions WHERE id_transaction = ?", (a["id_transaction"],)).fetchone()
        a["transaction"] = dict(t) if t else None
        a["prediction"] = ligne_json(p, "motifs") if p else None
    if a["id_structure"]:
        s = conn.execute("SELECT * FROM structures WHERE id = ?", (a["id_structure"],)).fetchone()
        a["structure"] = ligne_json(s, "comptes", "transactions") if s else None
        if s:
            ids = json.loads(s["transactions"])
            a["transactions_du_groupe"] = [dict(r) for r in conn.execute(
                f"SELECT * FROM transactions WHERE id IN ({','.join('?' * len(ids))}) ORDER BY step", ids)]
    a["historique"] = [dict(h) for h in conn.execute(
        "SELECT * FROM historique_alertes WHERE id_alerte = ? ORDER BY id", (id_alerte,))]
    r = conn.execute("SELECT * FROM reponses_client WHERE id_alerte = ?", (id_alerte,)).fetchone()
    a["reponse_client"] = dict(r) if r else None
    a["partages"] = lister_partages_alerte(conn, id_alerte)
    return a


def changer_statut(conn, id_alerte, nouveau, utilisateur, commentaire=None):
    l = conn.execute("SELECT statut FROM alertes WHERE id = ?", (id_alerte,)).fetchone()
    if l is None:
        raise ErreurMetier("Alerte introuvable.")
    ancien = l["statut"]
    if nouveau not in TRANSITIONS:
        raise ErreurMetier(f"Statut inconnu : {nouveau}")
    if nouveau not in TRANSITIONS[ancien]:
        possibles = ", ".join(TRANSITIONS[ancien]) or "aucun (alerte clôturée)"
        raise ErreurMetier(f"Passage de « {ancien} » à « {nouveau} » impossible. Statuts possibles : {possibles}.")
    if nouveau in STATUTS_AVEC_JUSTIFICATION and not (commentaire or "").strip():
        raise ErreurMetier(f"Un commentaire est obligatoire pour passer l'alerte au statut « {nouveau} ».")
    assignee = utilisateur if nouveau == "En cours d'analyse" else None
    conn.execute("UPDATE alertes SET statut = ?, assignee = COALESCE(?, assignee) WHERE id = ?",
                 (nouveau, assignee, id_alerte))
    conn.execute("INSERT INTO historique_alertes (id_alerte, utilisateur, action, ancien_statut, nouveau_statut, "
                 "commentaire, date) VALUES (?, ?, 'Changement de statut', ?, ?, ?, ?)",
                 (id_alerte, utilisateur, ancien, nouveau, commentaire, maintenant()))
    conn.commit()
    journaliser(conn, utilisateur, "Changement de statut d'alerte",
                {"alerte": id_alerte, "ancien": ancien, "nouveau": nouveau})
    return detail_alerte(conn, id_alerte)


def commenter(conn, id_alerte, utilisateur, texte):
    if not (texte or "").strip():
        raise ErreurMetier("Le commentaire est vide.")
    if conn.execute("SELECT 1 FROM alertes WHERE id = ?", (id_alerte,)).fetchone() is None:
        raise ErreurMetier("Alerte introuvable.")
    conn.execute("INSERT INTO historique_alertes (id_alerte, utilisateur, action, commentaire, date) "
                 "VALUES (?, ?, 'Commentaire', ?, ?)", (id_alerte, utilisateur, texte.strip(), maintenant()))
    conn.commit()
    return detail_alerte(conn, id_alerte)


# ---------------------------------------------------------------------------
# Partage entre employés, avec accusé de réception
# ---------------------------------------------------------------------------
def partager(conn, id_alerte, expediteur, destinataires, type_fraude, message=None):
    if conn.execute("SELECT 1 FROM alertes WHERE id = ?", (id_alerte,)).fetchone() is None:
        raise ErreurMetier("Alerte introuvable.")
    if type_fraude not in TYPES_FRAUDE:
        raise ErreurMetier(f"Type de fraude inconnu. Types possibles : {', '.join(TYPES_FRAUDE)}")
    destinataires = sorted(set(destinataires) - {expediteur})
    if not destinataires:
        raise ErreurMetier("Choisir au moins un collègue destinataire.")
    actifs = {r[0] for r in conn.execute("SELECT nom_utilisateur FROM utilisateurs WHERE actif = 1 AND role = 'Analyste'")}
    inconnus = [d for d in destinataires if d not in actifs]
    if inconnus:
        raise ErreurMetier(f"Destinataire(s) inconnu(s), désactivé(s) ou non analyste(s) : {', '.join(inconnus)}")
    cur = conn.execute("INSERT INTO partages (id_alerte, expediteur, type_fraude, message, date) VALUES (?, ?, ?, ?, ?)",
                       (id_alerte, expediteur, type_fraude, message, maintenant()))
    conn.executemany("INSERT INTO destinataires_partage (id_partage, destinataire) VALUES (?, ?)",
                     [(cur.lastrowid, d) for d in destinataires])
    conn.execute("INSERT INTO historique_alertes (id_alerte, utilisateur, action, commentaire, date) "
                 "VALUES (?, ?, 'Partage', ?, ?)",
                 (id_alerte, expediteur, f"{type_fraude} – partagée avec {', '.join(destinataires)}", maintenant()))
    conn.commit()
    journaliser(conn, expediteur, "Partage d'alerte", {"alerte": id_alerte, "destinataires": destinataires})
    return lire_partage(conn, cur.lastrowid)


def lire_partage(conn, id_partage):
    p = conn.execute("SELECT * FROM partages WHERE id = ?", (id_partage,)).fetchone()
    if p is None:
        raise ErreurMetier("Partage introuvable.")
    d = dict(p)
    d["destinataires"] = [dict(r) for r in conn.execute(
        "SELECT destinataire, statut, date_lecture FROM destinataires_partage WHERE id_partage = ?", (id_partage,))]
    return d


def lister_partages_alerte(conn, id_alerte):
    return [lire_partage(conn, r[0]) for r in conn.execute("SELECT id FROM partages WHERE id_alerte = ?", (id_alerte,))]


def mes_partages(conn, utilisateur):
    recus = [dict(r) for r in conn.execute(
        """SELECT p.*, d.statut, d.date_lecture, a.niveau FROM destinataires_partage d
           JOIN partages p ON p.id = d.id_partage JOIN alertes a ON a.id = p.id_alerte
           WHERE d.destinataire = ? ORDER BY p.id DESC""", (utilisateur,))]
    envoyes = [lire_partage(conn, r[0]) for r in conn.execute(
        "SELECT id FROM partages WHERE expediteur = ? ORDER BY id DESC", (utilisateur,))]
    return {"recus": recus, "envoyes": envoyes}


def accuser_reception(conn, id_partage, utilisateur, statut):
    if statut not in ("Reçu", "Pris en charge"):
        raise ErreurMetier("Statut d'accusé de réception possible : Reçu ou Pris en charge.")
    ligne = conn.execute("SELECT statut FROM destinataires_partage WHERE id_partage = ? AND destinataire = ?",
                         (id_partage, utilisateur)).fetchone()
    if ligne is None:
        raise ErreurMetier("Ce partage ne vous est pas destiné.")
    if ligne["statut"] == "Pris en charge":
        return lire_partage(conn, id_partage)          # on ne revient pas en arrière
    conn.execute("UPDATE destinataires_partage SET statut = ?, date_lecture = ? WHERE id_partage = ? AND destinataire = ?",
                 (statut, maintenant(), id_partage, utilisateur))
    conn.commit()
    return lire_partage(conn, id_partage)


# ---------------------------------------------------------------------------
# Espace client : opérations signalées du compte et réponse du client
# ---------------------------------------------------------------------------
REPONSES_CLIENT = {"Reconnue": "C'est bien moi", "Contestée": "Ce n'est pas moi"}


def alertes_du_client(conn, id_compte):
    """Alertes sur les transactions ÉMISES par ce compte (le client ne voit jamais les autres comptes)."""
    lignes = conn.execute(
        """SELECT a.id, a.niveau, a.statut, t.id AS id_transaction, t.date_heure, t.type, t.montant,
                  t.compte_destinataire, t.solde_avant_emetteur, t.solde_apres_emetteur,
                  r.reponse, r.commentaire AS commentaire_client, r.date AS date_reponse
           FROM alertes a JOIN transactions t ON t.id = a.id_transaction
           LEFT JOIN reponses_client r ON r.id_alerte = a.id
           WHERE t.compte_emetteur = ? ORDER BY t.step DESC, a.id DESC""", (id_compte,)).fetchall()
    compte = conn.execute("SELECT id_compte, nom_client FROM comptes WHERE id_compte = ?", (id_compte,)).fetchone()
    return {"compte": dict(compte) if compte else {"id_compte": id_compte, "nom_client": None},
            "operations": [dict(l) for l in lignes]}


def repondre_client(conn, id_alerte, id_compte, reponse, commentaire=None):
    if reponse not in REPONSES_CLIENT:
        raise ErreurMetier("Réponse possible : Reconnue (c'est moi) ou Contestée (ce n'est pas moi).")
    l = conn.execute("SELECT t.compte_emetteur FROM alertes a JOIN transactions t ON t.id = a.id_transaction "
                     "WHERE a.id = ?", (id_alerte,)).fetchone()
    if l is None or l["compte_emetteur"] != id_compte:
        raise ErreurMetier("Cette opération ne concerne pas votre compte.")
    if conn.execute("SELECT 1 FROM reponses_client WHERE id_alerte = ?", (id_alerte,)).fetchone():
        raise ErreurMetier("Vous avez déjà répondu pour cette opération.")
    date = maintenant()
    conn.execute("INSERT INTO reponses_client (id_alerte, id_compte, reponse, commentaire, date) VALUES (?, ?, ?, ?, ?)",
                 (id_alerte, id_compte, reponse, (commentaire or "").strip() or None, date))
    texte = f"Réponse du client : « {REPONSES_CLIENT[reponse]} »" + (f" – {commentaire.strip()}" if (commentaire or "").strip() else "")
    conn.execute("INSERT INTO historique_alertes (id_alerte, utilisateur, action, commentaire, date) "
                 "VALUES (?, ?, 'Réponse du client', ?, ?)", (id_alerte, id_compte, texte, date))
    conn.commit()
    journaliser(conn, id_compte, "Réponse du client", {"alerte": id_alerte, "reponse": reponse})
    return {"id_alerte": id_alerte, "id_compte": id_compte, "reponse": reponse,
            "libelle": REPONSES_CLIENT[reponse], "date": date}
