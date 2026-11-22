"""
Tests de la logique utilisateurs / sécurité (sans serveur web).
Cahier des charges §5.1, §13.1.
"""
import pytest

from backend.base import connexion, creer_tables
from backend.securite import hacher_mot_de_passe, verifier_mot_de_passe, creer_jeton, lire_jeton
from backend import utilisateurs as svc


@pytest.fixture
def conn(tmp_path):
    c = connexion(tmp_path / "test.db")
    creer_tables(c)
    svc.creer_utilisateur(c, "admin", "Admin", "Admin2026!", "Administrateur")
    yield c
    c.close()


def test_mot_de_passe_hache_et_verifie():
    h = hacher_mot_de_passe("secret123")
    assert "secret123" not in h
    assert verifier_mot_de_passe("secret123", h)
    assert not verifier_mot_de_passe("mauvais", h)


def test_jeton_valide_et_jeton_falsifie():
    j = creer_jeton("admin", "Administrateur")
    assert lire_jeton(j)["sub"] == "admin"
    assert lire_jeton(j[:-2] + "xx") is None


def test_authentification(conn):
    assert svc.authentifier(conn, "admin", "Admin2026!")["role"] == "Administrateur"
    assert svc.authentifier(conn, "admin", "faux") is None
    assert svc.authentifier(conn, "inconnu", "Admin2026!") is None


def test_mot_de_passe_jamais_renvoye(conn):
    assert all("mot_de_passe" not in u for u in svc.lister_utilisateurs(conn))


def test_regles_de_creation(conn):
    with pytest.raises(svc.ErreurMetier):
        svc.creer_utilisateur(conn, "x", "X", "court", "Analyste")          # mot de passe trop court
    with pytest.raises(svc.ErreurMetier):
        svc.creer_utilisateur(conn, "x", "X", "assezlong1", "Directeur")    # rôle inconnu
    with pytest.raises(svc.ErreurMetier):
        svc.creer_utilisateur(conn, "admin", "X", "assezlong1", "Analyste") # doublon


def test_compte_desactive_ne_peut_plus_se_connecter(conn):
    u = svc.creer_utilisateur(conn, "ana", "Ana", "Analyste2026!", "Analyste", par="admin")
    svc.modifier_utilisateur(conn, u["id"], "admin", actif=False)
    assert svc.authentifier(conn, "ana", "Analyste2026!") is None


def test_admin_ne_peut_pas_se_desactiver(conn):
    with pytest.raises(svc.ErreurMetier):
        svc.modifier_utilisateur(conn, 1, "admin", actif=False)


def test_parametres_controles(conn):
    with pytest.raises(svc.ErreurMetier):
        svc.modifier_parametre(conn, "seuil_alerte", "1.5", "admin")
    assert svc.modifier_parametre(conn, "seuil_alerte", "0.3", "admin")["seuil_alerte"]["valeur"] == "0.3"


def test_journal_trace_les_operations(conn):
    svc.authentifier(conn, "admin", "faux")
    actions = [l["action"] for l in svc.lire_journal(conn)]
    assert "Échec de connexion" in actions and "Création d'utilisateur" in actions
