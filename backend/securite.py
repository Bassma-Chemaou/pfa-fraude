"""
securite.py – Mots de passe et jetons d'authentification.

Cahier des charges §13.1 : authentification, gestion des droits, protection des informations.
  - les mots de passe sont hachés (PBKDF2-SHA256 avec un sel aléatoire), jamais stockés en clair
  - après connexion, l'utilisateur reçoit un jeton JWT signé, valable un temps limité
"""
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt

from backend.config import CLE_SECRETE, DUREE_JETON_MINUTES

ITERATIONS = 200_000


def hacher_mot_de_passe(mot_de_passe):
    sel = secrets.token_hex(16)
    empreinte = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), sel.encode(), ITERATIONS).hex()
    return f"{sel}${empreinte}"


def verifier_mot_de_passe(mot_de_passe, stocke):
    sel, empreinte = stocke.split("$")
    calcul = hashlib.pbkdf2_hmac("sha256", mot_de_passe.encode(), sel.encode(), ITERATIONS).hex()
    return hmac.compare_digest(calcul, empreinte)     # comparaison à temps constant


def creer_jeton(nom_utilisateur, role):
    expiration = datetime.now(timezone.utc) + timedelta(minutes=DUREE_JETON_MINUTES)
    return jwt.encode({"sub": nom_utilisateur, "role": role, "exp": expiration},
                      CLE_SECRETE, algorithm="HS256")


def lire_jeton(jeton):
    """Renvoie le contenu du jeton, ou None s'il est invalide ou expiré."""
    try:
        return jwt.decode(jeton, CLE_SECRETE, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None
