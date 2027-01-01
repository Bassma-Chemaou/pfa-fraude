# PFA – Plateforme intelligente de détection des fraudes bancaires

Détection des fraudes bancaires, analyse temporelle des graphes transactionnels
et assistance conversationnelle par Intelligence Artificielle.
EMSI – IIR option IASD – 2026/2027 – Encadrante : Pr. Houda Orchi

## Organisation

| Dossier | Contenu |
|---|---|
| `data/` | Dataset PaySim (`paysim.csv`), non versionné |
| `ml/` | Chargement, prétraitement, variables, modèles, SHAP |
| `backend/` | API FastAPI, base de données, WebSocket, assistant (GEMINI) |
| `frontend/` | Interface React |
| `tests/` | Tests automatiques |
| `resultats/` | Graphiques et résultats générés, non versionnés |
| `notebooks/` | Notebooks d'exploration (trace du travail) |

## Installation (Windows)

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

Sous macOS / Linux : `source .venv/bin/activate` à la place de la 2e ligne.

## Dataset

Au premier lancement, PaySim est téléchargé automatiquement depuis Kaggle
(`ealaxi/paysim1`) puis copié dans `data/paysim.csv`.
Si le téléchargement échoue : télécharger le CSV depuis
https://www.kaggle.com/datasets/ealaxi/paysim1, le renommer `paysim.csv`
et le placer dans `data/`.

## Lancement

| Étape | Commande | Résultats |
|---|---|---|
| Tests | `python -m pytest tests -v` | |
| 1. Exploration | `python -m ml.etape1_exploration` | `resultats/etape1/` |
| 2. Prétraitement et modèle de référence | `python -m ml.etape2_modele_reference` | `resultats/etape2/` |
| 3. Variables temporelles et de graphe, comparaison | `python -m ml.etape3_temporel_graphe` | `resultats/etape3/` |
| 4. Modèle final, niveaux de risque, SHAP, export | `python -m ml.etape4_modele_final` | `resultats/etape4/`, `resultats/modele_final/` |
| 5. Structures suspectes du graphe | `python -m ml.etape5_structures` | `resultats/etape5/` |

## Plateforme

| Étape | Commande |
|---|---|
| 6. Créer et remplir la base | `python -m backend.charger_donnees` |
| Lancer l'API | `uvicorn backend.api:app --reload` |
| Documentation de l'API | http://127.0.0.1:8000/docs |
| 7. Écouter les alertes en temps réel (2e terminal) | `python -m backend.ecouter_alertes` (ou `... <nom> <mot de passe>`) |

| 9. Vérifier la clé de l'assistant | `python -m backend.assistant --modeles` |
| 9. Poser une question en ligne de commande | `python -m backend.assistant "Pourquoi l'alerte 10925 est-elle suspecte ?"` |

Comptes de démonstration : `admin` / `Admin2026!` (Administrateur), `analyste` / `Analyste2026!` (Analyste),
`expert` / `Expert2026!` (Expert technique : page Modèle IA) et quelques clients, qui se connectent avec leur
numéro de compte PaySim et le mot de passe `Client2026!` (la liste s'affiche au lancement de `python -m backend.migrer_v2`).
Mise en ligne : voir `DEPLOIEMENT.md`.

Toutes les commandes se lancent depuis la racine du projet, avec l'environnement activé.
