"""
Tests des structures suspectes sur des scénarios synthétiques construits exprès.

Cahier des charges §10.3 : « des cas de test représentatifs devront montrer que la plateforme
reconnaît les comportements recherchés […] ; une prédiction à un instant donné ne devra pas
utiliser des transactions futures ».

Lancement : python -m pytest tests -v
"""
import pandas as pd

from ml.structures import (detecter_concentration, detecter_redistribution, detecter_cycles,
                           detecter_chaines, detecter_relations_repetees,
                           detecter_transferts_rapproches, detecter_hausse_activite,
                           detecter_changement_montant)


def tx(liste):
    """liste de (step, type, montant, emetteur, destinataire) -> DataFrame de transactions."""
    return pd.DataFrame([{"idTransaction": i, "step": s, "type": t, "amount": m,
                          "nameOrig": o, "nameDest": d}
                         for i, (s, t, m, o, d) in enumerate(liste)])


# ----- Concentration -----
def test_concentration_detectee():
    df = tx([(1, "TRANSFER", 100, "A", "M"), (2, "TRANSFER", 200, "B", "M"), (3, "TRANSFER", 300, "C", "M")])
    s = detecter_concentration(df, fenetre=24, min_sources=3)
    assert len(s) == 1 and set(s[0]["comptes"]) == {"A", "B", "C", "M"} and s[0]["step_fin"] == 3


def test_concentration_hors_fenetre_ignoree():
    df = tx([(1, "TRANSFER", 100, "A", "M"), (2, "TRANSFER", 200, "B", "M"), (60, "TRANSFER", 300, "C", "M")])
    assert detecter_concentration(df, fenetre=24, min_sources=3) == []


def test_concentration_meme_source_ne_compte_qu_une_fois():
    df = tx([(1, "TRANSFER", 100, "A", "M"), (2, "TRANSFER", 200, "A", "M"), (3, "TRANSFER", 300, "A", "M")])
    assert detecter_concentration(df, fenetre=24, min_sources=3) == []


# ----- Redistribution -----
def test_redistribution_detectee():
    df = tx([(1, "TRANSFER", 900, "X", "R"),
             (2, "TRANSFER", 300, "R", "B1"), (2, "TRANSFER", 300, "R", "B2"), (3, "TRANSFER", 300, "R", "B3")])
    s = detecter_redistribution(df, fenetre=24, min_beneficiaires=3)
    assert len(s) == 1 and s[0]["step_fin"] == 3


def test_envois_avant_la_reception_ne_sont_pas_une_redistribution():
    # R envoie AVANT de recevoir : ce n'est pas une redistribution de l'argent reçu
    df = tx([(1, "TRANSFER", 300, "R", "B1"), (1, "TRANSFER", 300, "R", "B2"), (1, "TRANSFER", 300, "R", "B3"),
             (2, "TRANSFER", 900, "X", "R")])
    assert detecter_redistribution(df, fenetre=24, min_beneficiaires=3) == []


# ----- Cycles -----
def test_cycle_detecte():
    df = tx([(1, "TRANSFER", 500, "A", "B"), (2, "TRANSFER", 480, "B", "C"), (3, "TRANSFER", 460, "C", "A")])
    s = detecter_cycles(df, fenetre=72)
    assert len(s) == 1 and s[0]["comptes"] == ["A", "B", "C"]


def test_cycle_qui_ne_respecte_pas_le_temps_n_est_pas_detecte():
    # A -> B (step 1), C -> A (step 2), B -> C (step 3) : les arêtes forment un cycle, mais quel que
    # soit le point de départ, un transfert arrive avant le précédent : l'argent ne peut pas circuler
    df = tx([(1, "TRANSFER", 500, "A", "B"), (2, "TRANSFER", 460, "C", "A"), (3, "TRANSFER", 480, "B", "C")])
    assert detecter_cycles(df, fenetre=72) == []


# ----- Chaînes -----
def test_chaine_detectee():
    df = tx([(1, "TRANSFER", 1000, "A", "B"), (2, "TRANSFER", 990, "B", "C"), (3, "TRANSFER", 980, "C", "D")])
    s = detecter_chaines(df, fenetre=24, longueur_min=3)
    assert len(s) == 1 and s[0]["comptes"] == ["A", "B", "C", "D"]


def test_chaine_trop_courte_ignoree():
    df = tx([(1, "TRANSFER", 1000, "A", "B"), (2, "TRANSFER", 990, "B", "C")])
    assert detecter_chaines(df, fenetre=24, longueur_min=3) == []


# ----- Relations répétées et transferts rapprochés -----
def test_relations_repetees():
    df = tx([(1, "PAYMENT", 10, "A", "B"), (5, "PAYMENT", 10, "A", "B"), (9, "PAYMENT", 10, "A", "B")])
    assert len(detecter_relations_repetees(df, fenetre=24, min_transactions=3)) == 1


def test_transferts_rapproches():
    df = tx([(1, "TRANSFER", 10, "A", "B"), (1, "TRANSFER", 10, "A", "C"), (2, "TRANSFER", 10, "A", "D"),
             (40, "TRANSFER", 10, "Z", "B")])
    s = detecter_transferts_rapproches(df, fenetre=1, min_transferts=3)
    assert len(s) == 1 and s[0]["comptes"][0] == "A"


# ----- Hausse d'activité et changement de montant -----
def test_hausse_activite():
    calme = [(24 * j, "PAYMENT", 10, "A", f"M{j}") for j in range(5)]          # 1 opération par jour
    pic = [(24 * 5 + h, "PAYMENT", 10, "A", f"N{h}") for h in range(6)]          # 6 opérations le jour 5
    s = detecter_hausse_activite(tx(calme + pic), facteur=3, min_transactions=5)
    assert any(x["comptes"] == ["A"] and x["step_debut"] >= 120 for x in s)


def test_changement_de_montant():
    df = tx([(1, "TRANSFER", 100, "X1", "D"), (2, "TRANSFER", 120, "X2", "D"), (3, "TRANSFER", 80, "X3", "D"),
             (4, "TRANSFER", 5000, "X4", "D")])
    s = detecter_changement_montant(df, facteur=10, historique_min=3)
    assert len(s) == 1 and s[0]["step_fin"] == 4


def test_une_structure_n_utilise_pas_le_futur():
    # La concentration est complète au step 3 : la transaction du step 10 n'en fait pas partie
    df = tx([(1, "TRANSFER", 100, "A", "M"), (2, "TRANSFER", 200, "B", "M"), (3, "TRANSFER", 300, "C", "M"),
             (10, "TRANSFER", 400, "D", "M")])
    s = detecter_concentration(df, fenetre=24, min_sources=3)
    assert s[0]["step_fin"] == 3 and 3 not in s[0]["transactions"]
