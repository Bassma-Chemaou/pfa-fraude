"""
modele_ia.py – Informations de la page « Modèle IA » (profil Expert technique).

Demande de l'encadrante : montrer COMMENT le modèle a été entraîné, TOUS les modèles essayés,
leurs métriques, POURQUOI on a choisi ces métriques et ce modèle, l'explicabilité (SHAP)
et la structure de l'assistant conversationnel (agent LLM).

Aucun réentraînement : les chiffres ci-dessous sont ceux produits par les scripts ml/etape1 à
ml/etape5 (fichiers resultats/etapeX/synthese.txt). Ils sont recopiés ici pour que la page
fonctionne aussi sur un serveur en ligne, où le dossier resultats/ (trop lourd) n'est pas déployé.
Si resultats/modele_final/config_modele.json existe, les seuils et métriques du modèle final
sont relus dans ce fichier (source de vérité).
"""
import json

from backend.config import DOSSIER_MODELE, LLM_MODELE, LLM_MODELES_SECOURS

FRAUDES_TEST = 4007          # fraudes de la période de test (TRANSFER + CASH_OUT, steps 377 à 743)


def _metriques(nom, pr_auc, manquees, fausses, temps_s=None, fraudes=FRAUDES_TEST, **autres):
    """Complète précision, rappel et F1 à partir des fraudes manquées et des fausses alertes."""
    detectees = fraudes - manquees
    precision = detectees / (detectees + fausses) if detectees + fausses else 0.0
    rappel = detectees / fraudes
    f1 = 2 * precision * rappel / (precision + rappel) if precision + rappel else 0.0
    return {"nom": nom, "pr_auc": pr_auc, "precision": round(precision, 4), "rappel": round(rappel, 4),
            "f1": round(f1, 4), "fraudes_manquees": manquees, "fausses_alertes": fausses,
            "fraudes_detectees": detectees, "temps_s": temps_s, **autres}


# ---------------------------------------------------------------------------
# 1. Données et préparation (étapes 1 et 2)
# ---------------------------------------------------------------------------
DONNEES = {
    "jeu": "PaySim (Kaggle) – simulation de transactions de paiement mobile, 743 heures (≈ 31 jours)",
    "transactions": 6_362_620,
    "fraudes": 8_213,
    "taux_fraude_pct": 0.13,
    "ratio": "1 fraude pour 774 transactions normales",
    "fraudes_par_type": {"TRANSFER": 4097, "CASH_OUT": 4116, "CASH_IN": 0, "PAYMENT": 0, "DEBIT": 0},
    "perimetre": "Seuls TRANSFER et CASH_OUT contiennent des fraudes : le modèle est entraîné sur ces deux types "
                 "(2 770 393 transactions, 8 197 fraudes après suppression de 16 montants nuls).",
    "decoupage": [
        {"ensemble": "Entraînement", "steps": "1 – 322", "lignes": 1_938_481, "fraudes": 3630, "taux_pct": 0.187,
         "role": "apprendre le modèle"},
        {"ensemble": "Validation", "steps": "323 – 376", "lignes": 415_628, "fraudes": 560, "taux_pct": 0.135,
         "role": "choisir le modèle et les seuils"},
        {"ensemble": "Test", "steps": "377 – 743", "lignes": 416_284, "fraudes": 4007, "taux_pct": 0.963,
         "role": "mesurer le résultat final, une seule fois ; c'est aussi la période rejouée par la plateforme"},
    ],
    "pourquoi_chronologique": "Le découpage suit le temps (passé → futur) et non un tirage au hasard : en "
                              "situation réelle, le modèle prédit des transactions qui arrivent APRÈS son "
                              "entraînement. Un tirage aléatoire mélangerait passé et futur et gonflerait les scores.",
    "desequilibre": {
        "poids": 533,
        "explication": "Une fraude compte 533 fois plus qu'une transaction normale pendant l'entraînement "
                       "(nombre de normales ÷ nombre de fraudes). Sans cela, le modèle apprendrait à toujours "
                       "répondre « normal », ce qui donne 99,87 % d'exactitude mais ne détecte aucune fraude.",
        "sous_echantillonnage": "Pour la Random Forest (plus lente) : 10 transactions normales gardées par "
                                "fraude, soit 39 930 lignes dont 3 630 fraudes.",
    },
}

# ---------------------------------------------------------------------------
# 2. Métriques choisies et pourquoi
# ---------------------------------------------------------------------------
METRIQUES = [
    {"nom": "PR-AUC", "principale": True,
     "definition": "Aire sous la courbe précision-rappel : résume en un seul nombre (0 à 1) la qualité du "
                   "classement des transactions, pour tous les seuils possibles.",
     "pourquoi": "C'est la métrique adaptée quand la classe à détecter est très rare (0,13 %). Un modèle au hasard "
                 "obtient environ 0,001 ; 1 est parfait. C'est elle qui sert à comparer et choisir les modèles."},
    {"nom": "Rappel",
     "definition": "Part des fraudes réelles que le modèle signale (fraudes détectées ÷ toutes les fraudes).",
     "pourquoi": "Une fraude manquée coûte cher à la banque et au client : on impose au moins 95 % de rappel "
                 "pour fixer le seuil d'alerte."},
    {"nom": "Précision",
     "definition": "Part des alertes qui sont de vraies fraudes (vraies fraudes ÷ alertes).",
     "pourquoi": "Elle mesure la charge inutile pour l'analyste : chaque fausse alerte doit être examinée."},
    {"nom": "F1",
     "definition": "Moyenne harmonique de la précision et du rappel.",
     "pourquoi": "Elle résume l'équilibre entre fraudes manquées et fausses alertes pour un seuil donné."},
    {"nom": "Fraudes manquées / fausses alertes",
     "definition": "Les deux erreurs possibles, en nombre de transactions (matrice de confusion).",
     "pourquoi": "Ce sont les chiffres qui parlent au métier : combien de fraudes passent, combien d'alertes "
                 "inutiles l'équipe doit traiter."},
    {"nom": "Exactitude (accuracy) – écartée",
     "definition": "Part des transactions bien classées.",
     "pourquoi": "Trompeuse ici : répondre toujours « normal » donne 99,87 % d'exactitude sans détecter une seule "
                 "fraude. Elle n'est donc pas utilisée."},
]

# ---------------------------------------------------------------------------
# 3. Comparaison des algorithmes (étape 2)
# ---------------------------------------------------------------------------
ALGORITHMES = {
    "variables": "10 variables « de référence » : type, montant, soldes avant/après de l'émetteur et du "
                 "destinataire, erreurs de solde, compte vidé, soldes du destinataire nuls.",
    "candidats": [
        {"nom": "Régression logistique",
         "principe": "Modèle linéaire : une somme pondérée des variables transformée en score entre 0 et 1. "
                     "Simple, rapide et facile à expliquer.",
         "reglages": "Variables standardisées, class_weight = « balanced », 1 000 itérations maximum, "
                     "entraînée sur tout l'ensemble d'entraînement.",
         **_metriques("Régression logistique", 1.0000, 0, 32, 21, fraudes=560, roc_auc=1.0000)},
        {"nom": "Random Forest",
         "principe": "Forêt de 200 arbres de décision entraînés sur des sous-ensembles différents ; le score est "
                     "le vote moyen des arbres. Capte les interactions entre variables.",
         "reglages": "200 arbres, au moins 2 exemples par feuille, entraînée sur l'échantillon rééquilibré "
                     "(39 930 lignes).",
         **_metriques("Random Forest", 0.9971, 0, 4, 41, fraudes=560, roc_auc=1.0000)},
        {"nom": "XGBoost",
         "principe": "Gradient boosting : 400 petits arbres construits l'un après l'autre, chacun corrige les "
                     "erreurs des précédents. Très performant sur des données tabulaires, rapide et explicable "
                     "avec SHAP.",
         "reglages": "400 arbres, profondeur 6, taux d'apprentissage 0,1, 80 % des lignes et des variables par "
                     "arbre, scale_pos_weight = 533, critère d'arrêt PR-AUC.",
         **_metriques("XGBoost", 0.9999, 0, 12, 147, fraudes=560, roc_auc=1.0000)},
    ],
    "ensemble": "Validation (560 fraudes), seuil 0,5",
    "resultat": "Les trois algorithmes obtiennent des scores presque parfaits (PR-AUC ≥ 0,997), et la régression "
                "logistique garde encore PR-AUC = 0,9989 sur le test (5 fraudes manquées, 14 fausses alertes).",
    "diagnostic": "Des scores aussi parfaits sont suspects. L'exploration (étape 1) montre pourquoi : dans PaySim, "
                  "97,8 % des fraudes vident le compte émetteur (0 % des normales). Les SOLDES trahissent donc la "
                  "fraude : c'est un artefact de la simulation, qu'une vraie banque n'observe pas ainsi. Le "
                  "modèle apprend cet artefact au lieu d'apprendre à reconnaître une fraude.",
    "decision": "On retire les soldes et on travaille dans un scénario RÉALISTE (type + montant seulement), "
                "enrichi par le temps et par le graphe des transactions (étape 3). XGBoost est retenu pour la "
                "suite : c'est le meilleur compromis entre performance, rapidité sur 2,7 millions de lignes et "
                "explicabilité exacte avec SHAP (TreeSHAP).",
}

# ---------------------------------------------------------------------------
# 4. Expériences sur le même jeu de test (étapes 3 et 4)
# ---------------------------------------------------------------------------
EXPERIENCES = [
    _metriques("R0 – Réaliste : type + montant", 0.0489, 145, 355_167, 80, code="R0", famille="Réaliste",
               variables="2 variables", commentaire="Sans soldes, le type et le montant seuls ne suffisent pas."),
    _metriques("R1 – Réaliste + temporel", 0.8286, 62, 8_405, 125, code="R1", famille="Réaliste",
               variables="2 + 9 temporelles", commentaire="Le temps fait passer la PR-AUC de 0,05 à 0,83."),
    _metriques("R2 – Réaliste + graphe", 0.3580, 163, 265_524, 111, code="R2", famille="Réaliste",
               variables="2 + 7 de graphe", commentaire="Le graphe aide, mais moins : le réseau PaySim est peu connecté."),
    _metriques("R3 – Réaliste + temporel + graphe", 0.8579, 74, 7_754, 140, code="R3", famille="Réaliste",
               variables="2 + 9 + 7 = 18", commentaire="Meilleure combinaison réaliste."),
    _metriques("C0 – Complet : avec les soldes", 0.9999, 3, 5, 120, code="C0", famille="Complet",
               variables="10 de référence", commentaire="Presque parfait grâce à l'artefact des soldes."),
    _metriques("C1 – Complet + temporel + graphe", 1.0000, 3, 0, 161, code="C1", famille="Complet",
               variables="10 + 9 + 7", commentaire="Le temps et le graphe n'apportent presque rien quand les soldes trichent."),
    _metriques("F – Modèle final (13 variables)", 0.8298, 20, 9_075, 120, code="F", famille="Final",
               variables="13 variables", commentaire="R3 nettoyé : variables sans effet et PageRank de l'émetteur retirés.",
               retenu=True),
    _metriques("F' – Test de robustesse", 0.4066, 34, 274_672, 167, code="F'", famille="Final",
               variables="13 sans le motif transfert → retrait",
               commentaire="Sans l'indice « même montant juste avant », la PR-AUC chute : c'est le signal le plus fort."),
]

APPORTS = [
    {"ajout": "Temporel", "gain_pr_auc": 0.7798},
    {"ajout": "Graphe", "gain_pr_auc": 0.3091},
    {"ajout": "Temporel + graphe", "gain_pr_auc": 0.8090},
]

# ---------------------------------------------------------------------------
# 5. Modèle final (étape 4)
# ---------------------------------------------------------------------------
VARIABLES_FINALES = [
    ("est_transfert", "Transaction", "L'opération est un TRANSFER (1) ou un CASH_OUT (0)."),
    ("log_amount", "Transaction", "Montant de l'opération (en logarithme, pour réduire l'écart entre petits et gros montants)."),
    ("heure", "Temporel", "Heure de la journée (0 à 23)."),
    ("est_nuit", "Temporel", "Opération entre 0 h et 7 h, où l'activité normale est faible."),
    ("activite_heure_prec", "Temporel", "Nombre de transactions dans toute la banque pendant l'heure précédente."),
    ("dest_nb_recus_1h", "Temporel", "Nombre de réceptions du destinataire dans la dernière heure."),
    ("dest_nb_recus_24h", "Temporel", "Nombre de réceptions du destinataire dans les dernières 24 h."),
    ("dest_temps_depuis_dernier", "Temporel", "Heures écoulées depuis la dernière réception du destinataire."),
    ("ratio_montant_moy_dest", "Temporel", "Montant comparé à la moyenne habituellement reçue par le destinataire."),
    ("nb_transferts_meme_montant", "Temporel", "Transferts du même montant juste avant, dans la même heure (schéma transfert → retrait)."),
    ("dest_nb_recus_avant", "Graphe", "Nombre total de transactions reçues par le destinataire auparavant."),
    ("dest_nouveau", "Graphe", "Le destinataire n'a jamais été vu dans le réseau."),
    ("pagerank_dest_relatif", "Graphe", "Importance du destinataire dans le réseau des transactions (PageRank), relative à la moyenne."),
]

MODELE_FINAL = {
    "algorithme": "XGBoost (gradient boosting d'arbres de décision)",
    "hyperparametres": [
        ("Nombre d'arbres (n_estimators)", "400"), ("Profondeur maximale (max_depth)", "6"),
        ("Taux d'apprentissage (learning_rate)", "0,1"), ("Part des lignes par arbre (subsample)", "0,8"),
        ("Part des variables par arbre (colsample_bytree)", "0,8"), ("Méthode de construction", "hist"),
        ("Poids des fraudes (scale_pos_weight)", "533"), ("Critère suivi (eval_metric)", "PR-AUC (aucpr)"),
        ("Graine aléatoire", "42 (résultats reproductibles)"),
    ],
    "hyperparametres_note": "Réglages standards de XGBoost, identiques dans toutes les expériences pour que la "
                            "comparaison soit juste. Aucune recherche systématique des hyperparamètres n'a été faite : "
                            "le gain vient des variables (temps, graphe), pas du réglage.",
    "variables_calcul": "Chaque variable n'utilise que les transactions PASSÉES (vérifié par les tests) : le modèle "
                        "ne « voit » jamais le futur.",
    "seuils": {
        "alerte": 0.2793, "eleve": 0.9950,
        "regle_alerte": "Plus petit score qui garde au moins 95 % des fraudes de la validation (rappel ≥ 95 %).",
        "regle_eleve": "Score à partir duquel au moins 80 % des alertes de la validation sont de vraies fraudes.",
        "note_score": "Le score est un indicateur de risque entre 0 et 1 qui sert à classer les transactions ; "
                      "ce n'est pas une probabilité calibrée.",
    },
    "resultats_test": {"pr_auc": 0.8298, "roc_auc": 0.9974, "precision": 0.3052, "rappel": 0.9950, "f1": 0.4672,
                       "fraudes_manquees": 20, "fausses_alertes": 9075, "fraudes_detectees": 3987},
    "confusion": {"vraies_normales": 403_202, "fausses_alertes": 9_075, "fraudes_manquees": 20, "fraudes_detectees": 3_987},
    "niveaux": [
        {"niveau": "Faible", "normales": 403_202, "fraudes": 20, "taux_fraude_pct": 0.00, "part_fraudes_pct": 0.5},
        {"niveau": "Modéré", "normales": 7_209, "fraudes": 765, "taux_fraude_pct": 9.59, "part_fraudes_pct": 19.1},
        {"niveau": "Élevé", "normales": 1_866, "fraudes": 3_222, "taux_fraude_pct": 63.33, "part_fraudes_pct": 80.4},
    ],
    "alertes_test": "13 062 alertes sur 416 284 transactions (3,1 %)",
    "erreurs": [
        "Fausses alertes (9 075) : presque toujours des TRANSFER (93,8 %) vers un destinataire nouveau (99,3 %) – "
        "elles ressemblent aux fraudes, d'où l'intérêt de la vérification par l'analyste et par le client.",
        "Fraudes manquées (20) : uniquement des TRANSFER, en journée, sans le motif transfert → retrait du même "
        "montant – le signal le plus révélateur est absent.",
    ],
}

# ---------------------------------------------------------------------------
# 6. Explicabilité (SHAP)
# ---------------------------------------------------------------------------
EXPLICABILITE = {
    "methode": "SHAP (TreeSHAP, calcul exact pour les arbres de XGBoost) : pour chaque transaction, la contribution "
               "de chaque variable au score. Les contributions positives sont traduites en phrases et en "
               "pourcentages : ce sont les « motifs de signalement » affichés à l'analyste.",
    "groupes": [{"groupe": "Temporel", "part_pct": 60.4}, {"groupe": "Transaction", "part_pct": 26.3},
                {"groupe": "Graphe", "part_pct": 13.3}],
    "lecture": "Plus de la moitié de l'explication vient du temps : c'est la succession des opérations (transfert "
               "puis retrait du même montant, destinataire inactif, heure) qui révèle la fraude, plus que la "
               "transaction seule.",
    "importance_r3": ["nb_transferts_meme_montant", "dest_temps_depuis_dernier", "est_transfert",
                      "dest_nb_recus_avant", "ratio_montant_moy_dest"],
    "exemples": [
        {"id_transaction": 6290957, "type": "TRANSFER", "montant": 10_000_000.00, "score": 1.000, "niveau": "Élevé",
         "realite": "Fraude", "motifs": [
             ("Temporel", "Activité bancaire de l'heure précédente : 12 transactions", 28.9),
             ("Transaction", "Montant de l'opération : 10 000 000,00 DH", 24.8),
             ("Graphe", "Destinataire jamais vu auparavant (aucun historique de réception)", 23.5),
             ("Transaction", "Opération de type TRANSFER", 15.1),
             ("Temporel", "Opération effectuée à 13h", 7.8)]},
        {"id_transaction": 5964741, "type": "TRANSFER", "montant": 4_160_888.06, "score": 0.972, "niveau": "Modéré",
         "realite": "Fraude", "motifs": [
             ("Graphe", "Destinataire jamais vu auparavant (aucun historique de réception)", 44.6),
             ("Transaction", "Opération de type TRANSFER", 26.1),
             ("Transaction", "Montant de l'opération : 4 160 888,06 DH", 15.9),
             ("Temporel", "Opération effectuée à 22h", 13.4)]},
        {"id_transaction": 6099422, "type": "TRANSFER", "montant": 1_168_272.12, "score": 0.996, "niveau": "Élevé",
         "realite": "Normale (fausse alerte)", "motifs": [
             ("Temporel", "Activité bancaire de l'heure précédente : 14 transactions", 39.9),
             ("Graphe", "Destinataire jamais vu auparavant (aucun historique de réception)", 35.0),
             ("Transaction", "Opération de type TRANSFER", 22.3),
             ("Temporel", "Opération effectuée à 18h", 2.8)]},
    ],
}

# ---------------------------------------------------------------------------
# 7. Assistant conversationnel (agent LLM)
# ---------------------------------------------------------------------------
PRINCIPE_ASSISTANT = [
    ("1. Question", "L'employé pose sa question en français dans la page Assistant."),
    ("2. Consignes", "La plateforme envoie au LLM des consignes (rôle de l'utilisateur, règles : ne pas inventer, "
                     "citer les références, ne jamais confirmer une fraude) et la liste des outils disponibles."),
    ("3. Appel d'outils", "Le LLM ne voit PAS la base de données : il demande un outil (ex. detail_alerte), que la "
                          "plateforme exécute avec les droits de l'utilisateur connecté."),
    ("4. Résultats filtrés", "Les résultats sont renvoyés au LLM sans les données personnelles du client, "
                             "limités en taille. Jusqu'à 6 appels d'outils par question."),
    ("5. Réponse", "Le LLM rédige la réponse à partir de ces seuls résultats ; la plateforme affiche les "
                   "transactions et alertes citées et enregistre l'échange (traçabilité)."),
]


def _structure_assistant():
    from backend.assistant import MAX_CARACTERES, MAX_TOURS, OUTILS
    return {
        "type": "Agent LLM à appel d'outils (function calling)",
        "fournisseur": "Google Gemini, via une API compatible OpenAI (un autre service compatible peut être branché)",
        "modele": LLM_MODELE,
        "modeles_secours": LLM_MODELES_SECOURS,
        "max_appels_outils": MAX_TOURS,
        "max_caracteres_resultat": MAX_CARACTERES,
        "principe": [{"etape": e, "texte": t} for e, t in PRINCIPE_ASSISTANT],
        "outils": [{"nom": o["function"]["name"], "description": o["function"]["description"],
                    "parametres": sorted(o["function"]["parameters"]["properties"])} for o in OUTILS],
        "securite": [
            "La clé d'API reste dans le fichier .env du serveur, jamais dans le navigateur ni dans GitHub.",
            "Chaque outil respecte les droits du profil connecté (l'évaluation du modèle est réservée à l'Expert technique).",
            "Les coordonnées des clients sont retirées avant l'envoi au LLM.",
            "En cas de surcharge du service (codes 429/503), nouvel essai puis modèles de secours.",
        ],
    }


def rapport(conn=None):
    """Tout le contenu de la page Modèle IA. `conn` sert à lire les seuils actuels de la plateforme."""
    final = json.loads(json.dumps(MODELE_FINAL))
    fichier = DOSSIER_MODELE / "config_modele.json"
    if fichier.exists():
        config = json.loads(fichier.read_text(encoding="utf-8"))
        final["seuils"]["alerte"] = round(config.get("seuil_alerte", final["seuils"]["alerte"]), 4)
        final["seuils"]["eleve"] = round(config.get("seuil_eleve", final["seuils"]["eleve"]), 4)
    if conn is not None:
        p = {l["cle"]: l["valeur"] for l in conn.execute("SELECT cle, valeur FROM parametres")}
        final["seuils_plateforme"] = {"alerte": float(p.get("seuil_alerte", 0)), "eleve": float(p.get("seuil_eleve", 0))}
    final["variables"] = [{"nom": n, "groupe": g, "description": d} for n, g, d in VARIABLES_FINALES]
    final["hyperparametres"] = [{"nom": n, "valeur": v} for n, v in MODELE_FINAL["hyperparametres"]]
    expl = json.loads(json.dumps(EXPLICABILITE))
    for e in expl["exemples"]:
        e["motifs"] = [{"groupe": g, "texte": t, "poids_pct": p} for g, t, p in e["motifs"]]
    return {
        "donnees": DONNEES, "metriques": METRIQUES, "algorithmes": ALGORITHMES,
        "experiences": EXPERIENCES, "apports": APPORTS, "modele_final": final,
        "explicabilite": expl, "assistant": _structure_assistant(),
    }
