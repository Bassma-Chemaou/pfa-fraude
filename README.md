# FraudGuard – Plateforme intelligente de détection des fraudes bancaires

> Détection des transactions suspectes par Intelligence Artificielle, analyse temporelle des graphes transactionnels et assistance conversationnelle.

Projet de Fin d'Année – **EMSI Rabat**, 5e année IIR, option IASD – 2026/2027
Réalisé par **Bassma Chemaou El Fihri** et **Chaymae Yassine** · Encadrante : **Pr. Houda Orchi**

---

## Sommaire

1. [Présentation](#1-présentation)
2. [Fonctionnalités](#2-fonctionnalités)
3. [Profils et droits](#3-profils-et-droits)
4. [Architecture et technologies](#4-architecture-et-technologies)
5. [Résultats du modèle](#5-résultats-du-modèle)
6. [Organisation du dépôt](#6-organisation-du-dépôt)
7. [Installation](#7-installation)
8. [Pipeline IA](#8-pipeline-ia)
9. [Lancer la plateforme](#9-lancer-la-plateforme)
10. [Mise en ligne](#10-mise-en-ligne)
11. [Comptes de démonstration](#11-comptes-de-démonstration)
12. [Tests](#12-tests)
13. [Sécurité](#13-sécurité)
14. [Limites et perspectives](#14-limites-et-perspectives)

---

## 1. Présentation

La fraude bancaire est **rare** (0,13 % des transactions), se déroule **en plusieurs temps** (un transfert suivi d'un retrait) et passe par un **réseau de comptes**. Une opération isolée paraît souvent normale : c'est son enchaînement dans le temps et sa place dans le réseau qui la rendent suspecte.

FraudGuard attribue à chaque transaction un **indicateur de risque** calculé par un modèle XGBoost à partir de variables de transaction, de temps et de graphe, toutes calculées **uniquement avec le passé**. Chaque alerte est **expliquée en phrases** (SHAP), diffusée **en temps réel** aux employés, et l'analyste est accompagné jusqu'à sa décision. Le système ne dit jamais « c'est une fraude » : il classe, explique, et laisse la décision à l'humain.

**Jeu de données :** [PaySim](https://www.kaggle.com/datasets/ealaxi/paysim1) (Kaggle), 6 362 620 transactions simulées sur 743 heures. Les noms des clients utilisés dans la plateforme sont fictifs.

## 2. Fonctionnalités

| Domaine | Fonctionnalités |
|---|---|
| **Détection** | Score de risque, niveaux Faible / Modéré / Élevé, motifs SHAP traduits en phrases, 8 détecteurs de structures suspectes dans le graphe |
| **Temps réel** | Rejeu de la période de test heure par heure, diffusion des alertes par WebSocket (flux, notifications, badge) |
| **Investigation** | Jauge de risque, motifs, détails, chronologie, profil et réseau du compte, historique, réponse du client |
| **Cycle de vie** | Nouvelle → En cours d'analyse → Confirmée / Rejetée → Clôturée, commentaire obligatoire pour décider |
| **Partage** | Partage d'une alerte entre analystes : type de fraude, confirmation, notification instantanée, accusés « Reçu » et « Pris en charge » |
| **Espace client** | Le titulaire confirme (« C'est bien moi ») ou conteste (« Ce n'est pas moi ») une opération signalée |
| **Analyse** | Recherche et filtres des transactions, graphe transactionnel interactif, courbe temporelle unique (montants ou solde d'un compte), comptes les plus actifs |
| **Modèle IA** | Page dédiée à l'expert : données, métriques, comparaison des modèles, modèle final, SHAP, structure de l'assistant, seuils, évaluation en direct |
| **Assistant** | Questions en langage naturel (Gemini), réponses fondées uniquement sur les données, références citées |
| **Administration** | Utilisateurs et rôles, pilotage de la simulation, import CSV contrôlé, journal d'activité |
| **Ergonomie** | Bouton « ? » sur chaque page : guide simple et points techniques |

## 3. Profils et droits

La plateforme applique une **séparation des rôles** : chaque profil a ses propres droits, contrôlés côté serveur.

| Profil | Pages | Droits |
|---|---|---|
| **Analyste** | Tableau de bord, Alertes, Transactions, Graphe, Analyse temporelle, Assistant, Partages | Seul à décider sur une alerte ; partage avec d'autres analystes |
| **Administrateur** | Tableau de bord, Alertes et Transactions (lecture seule), Administration | Utilisateurs, simulation, import CSV, journal |
| **Expert technique** | Tableau de bord, Modèle IA, Assistant | Réglage des seuils de risque, évaluation du modèle |
| **Client** | Espace client | Confirmer ou contester ses propres opérations signalées |

La réponse d'un client informe l'analyste mais **ne modifie jamais le statut** d'une alerte.

## 4. Architecture et technologies

```
 Navigateur (React)  ──REST + WebSocket──▶  API FastAPI  ──SQL──▶  SQLite (16 tables)
                                              │    │
                          outils lecture seule│    │
                                              ▼    ▼
                                      Gemini (LLM)  Simulation + moteur XGBoost / SHAP
```

| Couche | Technologies |
|---|---|
| Données et IA | Python 3.10, pandas, numpy, scipy, scikit-learn, XGBoost, SHAP (TreeSHAP) |
| Backend | FastAPI, Uvicorn, WebSocket, asyncio, SQLite |
| Sécurité | JWT (HS256, 8 h), PBKDF2-SHA256 (200 000 itérations) |
| Frontend | React 19, Vite, Cytoscape.js, marked + DOMPurify, graphiques SVG |
| Assistant | Gemini avec appel d'outils (8 outils en lecture seule) |
| Tests | pytest 8.3.5 |
| Mise en ligne | Tunnel Cloudflare, Dockerfile |

## 5. Résultats du modèle

Évaluation sur le jeu de test (416 284 transactions, 4 007 fraudes), séparation **chronologique**, modèle construit **sans les soldes** (artefact du simulateur) :

| Modèle | PR-AUC | Rappel | Fraudes manquées | Fausses alertes |
|---|---|---|---|---|
| Référence (type + montant) | 0,049 | 96,4 % | 145 | 355 167 |
| + variables temporelles et de graphe | 0,858 | 98,2 % | 74 | 7 754 |
| **Modèle final (XGBoost, 13 variables)** | **0,830** | **99,5 %** | **20** | **9 075** |

- Seuils de risque : **0,2793** (alerte) et **0,9950** (élevé), calibrés sur la validation.
- **60 %** de l'explication SHAP provient des variables temporelles.

## 6. Organisation du dépôt

| Dossier / fichier | Contenu |
|---|---|
| `ml/` | Chargement, prétraitement, variables, modèles, explication SHAP, structures du graphe |
| `backend/` | API FastAPI, base de données, moteur, simulation temps réel, assistant, page Modèle IA |
| `frontend/` | Interface React (pages, composants, guides) |
| `tests/` | 121 tests automatisés |
| `data/` | `paysim.csv` et `plateforme.db` (non versionnés), `demo.db` (base de démonstration) |
| `resultats/` | Graphiques, modèle final et fichiers générés (non versionnés) |
| `notebooks/` | Notebooks d'exploration |
| `demarrer.ps1` | Lancement local de la plateforme (Windows) |
| `en_ligne.ps1` | Mise en ligne par tunnel Cloudflare (Windows) |
| `Dockerfile`, `render.yaml` | Fichiers prêts pour un hébergement classique |
| `DEPLOIEMENT.md`, `GUIDE_VERSION2.md` | Guides de déploiement et de la version 2 |

## 7. Installation

**Prérequis :** Python 3.10, Node.js 22 et npm, Git.

```bash
git clone https://github.com/Bassma-Chemaou/pfa-fraude.git
cd pfa-fraude
python -m venv .venv
.venv\Scripts\activate            # macOS / Linux : source .venv/bin/activate
pip install -r requirements.txt
```

**Configuration :** copier `.env.example` en `.env`, puis renseigner :

| Variable | Rôle |
|---|---|
| `PFA_CLE_SECRETE` | Clé de signature des jetons (32 caractères au moins) |
| `GEMINI_API_KEY` | Clé de l'API Gemini pour l'assistant |

> Le fichier `.env` est exclu du dépôt Git : ne jamais y publier de clé.

**Jeu de données :** au premier lancement, PaySim est téléchargé automatiquement depuis Kaggle (`ealaxi/paysim1`) et copié dans `data/paysim.csv`. En cas d'échec, télécharger le CSV depuis [Kaggle](https://www.kaggle.com/datasets/ealaxi/paysim1), le renommer `paysim.csv` et le placer dans `data/`.

## 8. Pipeline IA

Toutes les commandes se lancent depuis la racine du projet, environnement activé.

| Étape | Commande | Sorties |
|---|---|---|
| 1. Exploration | `python -m ml.etape1_exploration` | `resultats/etape1/` |
| 2. Prétraitement et modèle de référence | `python -m ml.etape2_modele_reference` | `resultats/etape2/` |
| 3. Variables temporelles et de graphe, comparaison | `python -m ml.etape3_temporel_graphe` | `resultats/etape3/` |
| 4. Modèle final, niveaux de risque, SHAP, export | `python -m ml.etape4_modele_final` | `resultats/etape4/`, `resultats/modele_final/` |
| 5. Structures suspectes du graphe | `python -m ml.etape5_structures` | `resultats/etape5/` |

## 9. Lancer la plateforme

**Préparer la base (une seule fois) :**

```bash
python -m backend.charger_donnees     # crée et remplit la base avec la période de test
python -m backend.migrer_v2           # ajoute les profils de la version 2
```

**Lancement rapide (Windows) :**

```powershell
powershell -ExecutionPolicy Bypass -File .\demarrer.ps1
```

**Lancement manuel (deux terminaux) :**

```bash
uvicorn backend.api:app --reload --port 8000        # terminal 1 : API
cd frontend && npm install && npm run dev            # terminal 2 : interface
```

| Adresse | Contenu |
|---|---|
| http://localhost:5173 | Plateforme |
| http://127.0.0.1:8000/docs | Documentation interactive de l'API (Swagger) |

**Outils en ligne de commande :**

| Usage | Commande |
|---|---|
| Écouter les alertes en temps réel | `python -m backend.ecouter_alertes <identifiant> <mot de passe>` |
| Vérifier la clé et les modèles Gemini | `python -m backend.assistant --modeles` |
| Diagnostiquer l'assistant | `python -m backend.assistant --diagnostic` |
| Poser une question à l'assistant | `python -m backend.assistant "Pourquoi l'alerte 10925 est-elle suspecte ?"` |

## 10. Mise en ligne

La plateforme est publiée gratuitement depuis le poste par un **tunnel Cloudflare**, sans compte ni carte bancaire :

```powershell
powershell -ExecutionPolicy Bypass -File .\en_ligne.ps1
```

Le script construit l'interface, lance l'API (qui sert aussi le site), ouvre le tunnel et affiche une adresse publique `https://…trycloudflare.com`, accessible depuis un ordinateur ou un téléphone. La version en ligne utilise la base de démonstration `data/demo.db` (8 heures simulées) et des scores précalculés.

- Le poste doit rester allumé pendant la démonstration.
- L'adresse change à chaque lancement.
- Détails et autres options d'hébergement : voir [`DEPLOIEMENT.md`](DEPLOIEMENT.md).

## 11. Comptes de démonstration

| Profil | Identifiant | Mot de passe |
|---|---|---|
| Administrateur | `admin` | `Admin2026!` |
| Analyste | `analyste`, `analyste2` | `Analyste2026!` |
| Expert technique | `expert` | `Expert2026!` |
| Client | numéro de compte PaySim (ex. `C1159477230`) | `Client2026!` |

La liste des comptes clients s'affiche au lancement de `python -m backend.migrer_v2`.

> Ces comptes sont réservés à la démonstration : changer les mots de passe avant tout usage réel.

## 12. Tests

```bash
python -m pytest tests -v
```

**121 tests automatisés** couvrent le chargement et la qualité des données, la séparation chronologique, l'absence de fuite d'information, les explications SHAP, les détecteurs de structures, la sécurité et les droits d'accès, le cycle de vie des alertes, le partage, l'import CSV, l'assistant, la séparation des rôles, l'espace client et la base de démonstration. Un faux moteur et un faux LLM permettent de tester sans modèle ni connexion Internet.

## 13. Sécurité

| Risque | Protection |
|---|---|
| Vol des mots de passe | Hachage PBKDF2-SHA256 avec sel, aucun mot de passe en clair |
| Usurpation de session | Jetons JWT signés, valables 8 heures |
| Accès non autorisé | Rôle vérifié côté serveur sur chaque route, refus 403 journalisé |
| Accès au compte d'un autre client | Identifiant du compte lu dans le jeton, jamais dans la requête |
| Hallucination de l'assistant | Accès aux données uniquement par outils en lecture seule, références citées |
| Fuite vers le LLM | Données personnelles retirées avant l'envoi |
| Fichier importé invalide | Contrôle de qualité avant import, refus motivé |
| Fuite des secrets | Clés dans `.env`, exclu du dépôt |

## 14. Limites et perspectives

**Limites :** données simulées (PaySim), dépendance au motif transfert puis retrait, graphe peu connecté, flux rejoué depuis une base locale, mise en ligne dépendante du poste, assistant dépendant d'un service externe.

**Perspectives :** validation sur des données bancaires réelles, réseaux de neurones sur graphes, réentraînement à partir des décisions des analystes et des réponses des clients, passage en production (file de messages, PostgreSQL, hébergement permanent).

---

*Projet académique réalisé à l'EMSI Rabat dans le cadre du PFA 2026/2027.*
