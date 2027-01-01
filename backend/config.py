"""
config.py – Paramètres de la plateforme (lus dans le fichier .env s'il existe).
"""
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
load_dotenv(RACINE / ".env")

# Base de données SQLite (un simple fichier)
CHEMIN_BASE = Path(os.getenv("PFA_BASE", RACINE / "data" / "plateforme.db"))

# Authentification (JWT)
CLE_SECRETE = os.getenv("PFA_CLE_SECRETE") or "cle-de-developpement-a-changer-absolument-0123456789"
DUREE_JETON_MINUTES = int(os.getenv("PFA_DUREE_JETON_MINUTES", "480"))   # 8 heures

# Rôles (cahier des charges §5.1, complété à la demande de l'encadrante)
ADMIN = "Administrateur"            # gère les comptes, la simulation, les imports et le journal
ANALYSTE = "Analyste"               # traite les alertes
EXPERT = "Expert technique"         # supervise le modèle d'IA : entraînement, métriques, seuils, SHAP
CLIENT = "Client"                   # titulaire d'un compte PaySim : confirme ou non ses opérations signalées
ROLES = (ADMIN, ANALYSTE, EXPERT, CLIENT)
PERSONNEL = (ADMIN, ANALYSTE, EXPERT)   # employés de la banque (le client n'en fait pas partie)

# Mot de passe des comptes clients de démonstration (créés par backend/migrer_v2.py)
MDP_CLIENT_DEMO = os.getenv("PFA_MDP_CLIENT_DEMO", "Client2026!")

# Statuts des alertes (cahier des charges §8.5)
STATUTS_ALERTE = ("Nouvelle", "En cours d'analyse", "Confirmée", "Rejetée", "Clôturée")

# PaySim donne le temps en « steps » (1 step = 1 heure). Pour afficher une date et une heure,
# on fixe arbitrairement le début de la simulation à cette date (step 1 = 00h00).
DEBUT_SIMULATION = datetime(2026, 1, 1, 0, 0)

# Fichiers produits par la partie IA
DOSSIER_MODELE = RACINE / "resultats" / "modele_final"
FICHIER_VARIABLES = RACINE / "resultats" / "etape3" / "variables.parquet"
CSV_PAYSIM = RACINE / "data" / "paysim.csv"

# Déploiement en ligne (voir DEPLOIEMENT.md)
#   PFA_MOTEUR = "modele" (défaut : vrai XGBoost) ou "precalcule" (scores calculés à l'avance
#                par backend/exporter_demo.py : ni XGBoost ni PaySim nécessaires sur le serveur)
#   PFA_BASE_INITIALE : base de démonstration copiée au démarrage si PFA_BASE n'existe pas encore
MOTEUR = os.getenv("PFA_MOTEUR", "modele")
BASE_INITIALE = os.getenv("PFA_BASE_INITIALE")
DOSSIER_SITE = RACINE / "frontend" / "dist"      # site React compilé (servi par l'API s'il existe)

# Origines autorisées à appeler l'API (serveur de développement React)
ORIGINES_FRONTEND = os.getenv("PFA_ORIGINES", "http://localhost:5173").split(",")

# Assistant conversationnel (API compatible OpenAI : Gemini par défaut, OpenRouter possible)
LLM_URL = os.getenv("LLM_URL", "https://generativelanguage.googleapis.com/v1beta/openai/")
LLM_CLE = os.getenv("LLM_CLE") or os.getenv("GEMINI_API_KEY") or os.getenv("OPENROUTER_API_KEY")
LLM_MODELE = os.getenv("LLM_MODELE", "gemini-3-flash-preview")
# Modèles essayés si le principal est surchargé (séparés par des virgules)
LLM_MODELES_SECOURS = [m.strip() for m in os.getenv("LLM_MODELES_SECOURS", "gemini-3.1-flash-lite,gemini-flash-latest").split(",")
                       if m.strip()]
