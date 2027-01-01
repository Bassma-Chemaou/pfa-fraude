"""
utilisateurs.py – Gestion des utilisateurs et des paramètres (logique, sans FastAPI).

Cahier des charges §5.1 : l'administrateur gère les comptes utilisateurs, attribue et modifie
les rôles, configure les paramètres et consulte le journal d'activité.
"""
from backend.base import journaliser, maintenant
from backend.config import ADMIN, CLIENT, EXPERT, ROLES
from backend.securite import hacher_mot_de_passe, verifier_mot_de_passe


class ErreurMetier(Exception):
    """Erreur prévue (donnée invalide, doublon...) à afficher à l'utilisateur."""


def _public(ligne):
    """Utilisateur sans son mot de passe."""
    return {k: ligne[k] for k in ("id", "nom_utilisateur", "nom_complet", "role", "actif", "cree_le")}


def creer_utilisateur(conn, nom_utilisateur, nom_complet, mot_de_passe, role, par="système"):
    if role not in ROLES:
        raise ErreurMetier(f"Rôle inconnu : {role}. Rôles possibles : {', '.join(ROLES)}")
    if len(mot_de_passe) < 8:
        raise ErreurMetier("Le mot de passe doit contenir au moins 8 caractères.")
    if role == CLIENT and conn.execute("SELECT 1 FROM comptes WHERE id_compte = ?", (nom_utilisateur,)).fetchone() is None:
        raise ErreurMetier("Pour un client, le nom d'utilisateur doit être un identifiant de compte existant "
                           "(ex. C1231006815).")
    if conn.execute("SELECT 1 FROM utilisateurs WHERE nom_utilisateur = ?", (nom_utilisateur,)).fetchone():
        raise ErreurMetier(f"L'utilisateur « {nom_utilisateur} » existe déjà.")
    cur = conn.execute(
        "INSERT INTO utilisateurs (nom_utilisateur, nom_complet, role, mot_de_passe, cree_le) VALUES (?, ?, ?, ?, ?)",
        (nom_utilisateur, nom_complet, role, hacher_mot_de_passe(mot_de_passe), maintenant()))
    conn.commit()
    journaliser(conn, par, "Création d'utilisateur", {"utilisateur": nom_utilisateur, "role": role})
    return trouver_utilisateur(conn, cur.lastrowid)


def trouver_utilisateur(conn, id_utilisateur):
    ligne = conn.execute("SELECT * FROM utilisateurs WHERE id = ?", (id_utilisateur,)).fetchone()
    if ligne is None:
        raise ErreurMetier("Utilisateur introuvable.")
    return _public(ligne)


def lister_utilisateurs(conn):
    return [_public(l) for l in conn.execute("SELECT * FROM utilisateurs ORDER BY id")]


def modifier_utilisateur(conn, id_utilisateur, par, role=None, actif=None, nom_complet=None):
    avant = trouver_utilisateur(conn, id_utilisateur)
    if role is not None and role not in ROLES:
        raise ErreurMetier(f"Rôle inconnu : {role}")
    if avant["nom_utilisateur"] == par and (actif is False or (role and role != avant["role"])):
        raise ErreurMetier("Un administrateur ne peut pas se désactiver ni changer son propre rôle.")
    changements = {k: v for k, v in {"role": role, "actif": actif, "nom_complet": nom_complet}.items()
                   if v is not None}
    for colonne, valeur in changements.items():
        conn.execute(f"UPDATE utilisateurs SET {colonne} = ? WHERE id = ?", (valeur, id_utilisateur))
    conn.commit()
    journaliser(conn, par, "Modification d'utilisateur",
                {"utilisateur": avant["nom_utilisateur"], "changements": changements})
    return trouver_utilisateur(conn, id_utilisateur)


def authentifier(conn, nom_utilisateur, mot_de_passe):
    """Renvoie l'utilisateur si le mot de passe est correct et le compte actif, sinon None."""
    ligne = conn.execute("SELECT * FROM utilisateurs WHERE nom_utilisateur = ?", (nom_utilisateur,)).fetchone()
    ok = ligne is not None and ligne["actif"] == 1 and verifier_mot_de_passe(mot_de_passe, ligne["mot_de_passe"])
    journaliser(conn, nom_utilisateur, "Connexion réussie" if ok else "Échec de connexion")
    return _public(ligne) if ok else None


# ---------------------------------------------------------------------------
# Paramètres et journal
# ---------------------------------------------------------------------------
def lire_parametres(conn):
    return {l["cle"]: {"valeur": l["valeur"], "description": l["description"]}
            for l in conn.execute("SELECT * FROM parametres ORDER BY cle")}


def modifier_parametre(conn, cle, valeur, par):
    if conn.execute("SELECT 1 FROM parametres WHERE cle = ?", (cle,)).fetchone() is None:
        raise ErreurMetier(f"Paramètre inconnu : {cle}")
    if cle in ("seuil_alerte", "seuil_eleve", "vitesse_simulation"):
        try:
            nombre = float(valeur)
        except ValueError:
            raise ErreurMetier(f"« {cle} » doit être un nombre.")
        if cle.startswith("seuil") and not 0 <= nombre <= 1:
            raise ErreurMetier("Un seuil doit être compris entre 0 et 1.")
    conn.execute("UPDATE parametres SET valeur = ? WHERE cle = ?", (str(valeur), cle))
    conn.commit()
    journaliser(conn, par, "Modification de paramètre", {"cle": cle, "valeur": valeur})
    return lire_parametres(conn)


# Qui peut modifier quel paramètre : les seuils du modèle relèvent de l'Expert technique,
# la vitesse de la simulation de l'Administrateur.
PROPRIETAIRE_PARAMETRE = {"seuil_alerte": EXPERT, "seuil_eleve": EXPERT, "vitesse_simulation": ADMIN}


def verifier_droit_parametre(cle, role):
    proprietaire = PROPRIETAIRE_PARAMETRE.get(cle)
    if proprietaire and proprietaire != role:
        raise ErreurMetier(f"Le paramètre « {cle} » est modifiable uniquement par le profil {proprietaire}.")


def lire_journal(conn, limite=100):
    return [dict(l) for l in conn.execute("SELECT * FROM journal ORDER BY id DESC LIMIT ?", (limite,))]
