"""
Tests de l'assistant conversationnel avec un FAUX modèle de langage (aucun appel réseau).
Cahier des charges §9.3 (données réelles, références, information manquante), §9.4 (droits,
pas de données sensibles), §10.2 (questions à l'assistant).
"""
import json

import pytest

from backend.assistant import ClientLLM, executer_outil, repondre
from backend.utilisateurs import ErreurMetier
from tests.test_alertes_transactions import conn, id_alerte  # noqa: F401  (réutilise la base de test)

ANALYSTE = {"nom_utilisateur": "ana", "nom_complet": "Ana", "role": "Analyste"}
ADMIN = {"nom_utilisateur": "admin", "nom_complet": "Admin", "role": "Administrateur"}
EXPERT = {"nom_utilisateur": "expert", "nom_complet": "Expert", "role": "Expert technique"}


class FauxLLM:
    """Joue un scénario : une liste de réponses préparées ; garde les messages reçus."""
    def __init__(self, *reponses):
        self.reponses, self.recus = list(reponses), []

    def completer(self, messages, outils):
        self.recus.append(json.loads(json.dumps(messages)))
        return self.reponses.pop(0)


def appel(nom, **arguments):
    return {"role": "assistant", "content": None,
            "tool_calls": [{"id": f"appel-{nom}", "type": "function",
                            "function": {"name": nom, "arguments": json.dumps(arguments)}}]}


def texte(t):
    return {"role": "assistant", "content": t}


def test_l_assistant_s_appuie_sur_les_donnees_et_cite_les_references(conn):
    llm = FauxLLM(appel("detail_transaction", id_transaction=3),
                  texte("La transaction 3 est en alerte (alerte 2) : motif de test."))
    r = repondre(conn, "Pourquoi la transaction 3 est-elle suspecte ?", ANALYSTE, client=llm)
    assert "transaction 3" in r["references"]
    assert r["outils_utilises"][0]["outil"] == "detail_transaction"
    resultat_outil = json.loads(llm.recus[1][-1]["content"])          # ce que le modèle a reçu
    assert resultat_outil["montant"] == 9000.0 and resultat_outil["score"] == 0.999


def test_consignes_interdisent_d_inventer_et_de_confirmer_une_fraude(conn):
    llm = FauxLLM(texte("Bonjour"))
    repondre(conn, "Bonjour", ANALYSTE, client=llm)
    consignes = llm.recus[0][0]["content"]
    assert "N'invente jamais" in consignes and "Ne confirme JAMAIS" in consignes


def test_information_manquante(conn):
    llm = FauxLLM(appel("detail_transaction", id_transaction=999999), texte("Cette transaction n'existe pas."))
    repondre(conn, "Détail de la transaction 999999", ANALYSTE, client=llm)
    assert "introuvable" in json.loads(llm.recus[1][-1]["content"])["erreur"]


def test_droits_respectes(conn):
    for profil in (ANALYSTE, ADMIN):            # version 2 : l'évaluation relève de l'Expert technique
        refus, _ = executer_outil(conn, "evaluation_modele", {}, profil)
        assert "Accès refusé" in refus["erreur"]
    ok, _ = executer_outil(conn, "evaluation_modele", {}, EXPERT)
    assert "fraudes_reelles" in ok


def test_aucune_coordonnee_client_envoyee_au_modele(conn):
    llm = FauxLLM(appel("profil_compte", id_compte="D1"), texte("Profil de D1."))
    repondre(conn, "Profil du compte D1", ANALYSTE, client=llm)
    envoye = llm.recus[1][-1]["content"]
    assert "@x.test" not in envoye and "email_client" not in envoye


def test_conversation_enregistree(conn):
    repondre(conn, "Synthèse des alertes", ANALYSTE,
             client=FauxLLM(appel("lister_alertes", niveau="Élevé"), texte("1 alerte élevée.")))
    ligne = conn.execute("SELECT * FROM conversations").fetchone()
    assert ligne["utilisateur"] == "ana" and "alerte" in ligne["references_json"]


def test_outil_inconnu_et_arguments_invalides(conn):
    llm = FauxLLM(appel("supprimer_tout"), appel("detail_alerte"), texte("Impossible."))
    r = repondre(conn, "?", ANALYSTE, client=llm)
    assert r["reponse"] == "Impossible."


def test_sans_cle_message_clair():
    with pytest.raises(ErreurMetier, match="clé"):
        ClientLLM(cle=None).completer([], [])


def test_question_vide(conn):
    with pytest.raises(ErreurMetier):
        repondre(conn, "   ", ANALYSTE, client=FauxLLM())


# ----- Robustesse face à un service surchargé -----
class FausseReponse:
    def __init__(self, code, contenu=None):
        self.status_code, self._contenu, self.text = code, contenu, str(contenu)

    def json(self):
        return self._contenu


def client_scenarise(monkeypatch, codes_par_modele):
    """ClientLLM dont les appels réseau sont remplacés : chaque modèle renvoie les codes prévus."""
    client = ClientLLM(cle="test", modele="principal", secours=["secours"])
    client.PAUSES = (0, 0)
    appels = []

    def envoyer(modele, messages, outils):
        appels.append(modele)
        code = codes_par_modele[modele].pop(0)
        return FausseReponse(code, {"choices": [{"message": {"role": "assistant", "content": modele}}]})
    monkeypatch.setattr(client, "_envoyer", envoyer)
    return client, appels


def test_reessaie_apres_une_surcharge_passagere(monkeypatch):
    client, appels = client_scenarise(monkeypatch, {"principal": [503, 200], "secours": []})
    assert client.completer([], [])["content"] == "principal" and appels == ["principal", "principal"]


def test_bascule_sur_le_modele_de_secours(monkeypatch):
    client, appels = client_scenarise(monkeypatch, {"principal": [503, 503, 503], "secours": [200]})
    assert client.completer([], [])["content"] == "secours" and client.modele_utilise == "secours"


def test_cle_refusee_pas_de_nouvel_essai(monkeypatch):
    client, appels = client_scenarise(monkeypatch, {"principal": [401], "secours": [200]})
    with pytest.raises(ErreurMetier, match="clé d'API invalide"):
        client.completer([], [])
    assert appels == ["principal"]
