"""
base.py – Base de données SQLite : connexion et création des tables.

Cahier des charges §12.3 : utilisateurs, comptes bancaires, transactions, résultats des analyses,
prédictions, indicateurs de risque, alertes, historique des alertes, conversations, traçabilité.
"""
import json
import sqlite3
from datetime import datetime

from backend.config import CHEMIN_BASE

SCHEMA = """
CREATE TABLE IF NOT EXISTS utilisateurs (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    nom_utilisateur  TEXT NOT NULL UNIQUE,
    nom_complet      TEXT NOT NULL,
    role             TEXT NOT NULL CHECK (role IN ('Administrateur', 'Analyste', 'Expert technique', 'Client')),
    mot_de_passe     TEXT NOT NULL,               -- haché, jamais en clair
    actif            INTEGER NOT NULL DEFAULT 1,
    cree_le          TEXT NOT NULL
);

-- Comptes bancaires et nom FICTIF du client
CREATE TABLE IF NOT EXISTS comptes (
    id_compte        TEXT PRIMARY KEY,
    nom_client       TEXT,
    email_client     TEXT,
    telephone_client TEXT
);

CREATE TABLE IF NOT EXISTS imports (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    utilisateur      TEXT,
    nom_fichier      TEXT,
    nb_lignes        INTEGER,
    statut           TEXT,                        -- 'Accepté' ou 'Refusé'
    messages         TEXT,                        -- erreurs et avertissements (JSON)
    date             TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS transactions (
    id                   INTEGER PRIMARY KEY,     -- idTransaction
    step                 INTEGER NOT NULL,
    date_heure           TEXT NOT NULL,
    type                 TEXT NOT NULL,
    montant              REAL NOT NULL,
    compte_emetteur      TEXT NOT NULL,
    compte_destinataire  TEXT NOT NULL,
    solde_avant_emetteur REAL, solde_apres_emetteur REAL,
    solde_avant_dest     REAL, solde_apres_dest     REAL,
    fraude_reelle        INTEGER,                 -- étiquette PaySim : évaluation uniquement
    traitee              INTEGER NOT NULL DEFAULT 0,  -- 1 = déjà analysée par la plateforme
    id_import            INTEGER REFERENCES imports(id)
);
CREATE INDEX IF NOT EXISTS ix_tx_step ON transactions(step);
CREATE INDEX IF NOT EXISTS ix_tx_emetteur ON transactions(compte_emetteur);
CREATE INDEX IF NOT EXISTS ix_tx_dest ON transactions(compte_destinataire);
CREATE INDEX IF NOT EXISTS ix_tx_traitee ON transactions(traitee, step);

-- Variables calculées pour les transactions IMPORTÉES (les transactions PaySim ont déjà les leurs)
CREATE TABLE IF NOT EXISTS variables_transactions (
    id_transaction   INTEGER PRIMARY KEY REFERENCES transactions(id),
    valeurs          TEXT NOT NULL                -- JSON {variable: valeur}
);

-- Résultat du modèle pour une transaction (prédiction + indicateur de risque + motifs)
CREATE TABLE IF NOT EXISTS predictions (
    id_transaction   INTEGER PRIMARY KEY REFERENCES transactions(id),
    score            REAL NOT NULL,               -- indicateur de risque, PAS une probabilité calibrée
    niveau           TEXT NOT NULL CHECK (niveau IN ('Faible', 'Modéré', 'Élevé')),
    statut_modele    TEXT NOT NULL CHECK (statut_modele IN ('Normale', 'Suspecte')),
    motifs           TEXT,                        -- JSON : principaux motifs (SHAP)
    version_modele   TEXT,
    date             TEXT NOT NULL
);

-- Structures suspectes du graphe (étape 5)
CREATE TABLE IF NOT EXISTS structures (
    id               INTEGER PRIMARY KEY,
    type             TEXT NOT NULL,
    comptes          TEXT NOT NULL,               -- JSON
    transactions     TEXT NOT NULL,               -- JSON
    step_debut       INTEGER, step_fin INTEGER,
    montant_total    REAL,
    description      TEXT
);

CREATE TABLE IF NOT EXISTS alertes (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    date_creation    TEXT NOT NULL,
    id_transaction   INTEGER REFERENCES transactions(id),   -- alerte sur une transaction
    id_structure     INTEGER REFERENCES structures(id),     -- ou sur un groupe de transactions
    niveau           TEXT NOT NULL,
    motifs           TEXT,                        -- JSON
    comptes          TEXT,                        -- JSON : comptes impliqués
    statut           TEXT NOT NULL DEFAULT 'Nouvelle'
                     CHECK (statut IN ('Nouvelle', 'En cours d''analyse', 'Confirmée', 'Rejetée', 'Clôturée')),
    assignee         TEXT
);
CREATE INDEX IF NOT EXISTS ix_alertes_statut ON alertes(statut, niveau);

CREATE TABLE IF NOT EXISTS historique_alertes (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    id_alerte        INTEGER NOT NULL REFERENCES alertes(id),
    utilisateur      TEXT NOT NULL,
    action           TEXT NOT NULL,               -- création, changement de statut, commentaire, partage
    ancien_statut    TEXT, nouveau_statut TEXT,
    commentaire      TEXT,
    date             TEXT NOT NULL
);

-- Réponse du client (Espace client) sur une opération de son compte signalée par une alerte.
-- La réponse INFORME l'analyste : elle ne change jamais le statut de l'alerte toute seule.
CREATE TABLE IF NOT EXISTS reponses_client (
    id_alerte        INTEGER PRIMARY KEY REFERENCES alertes(id),   -- une seule réponse par alerte
    id_compte        TEXT NOT NULL,
    reponse          TEXT NOT NULL CHECK (reponse IN ('Reconnue', 'Contestée')),
    commentaire      TEXT,
    date             TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS conversations (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    utilisateur      TEXT NOT NULL,
    question         TEXT NOT NULL,
    reponse          TEXT,
    references_json  TEXT,                        -- transactions / alertes consultées
    date             TEXT NOT NULL
);

-- Journal d'activité (traçabilité, §5.1 et §13.1)
CREATE TABLE IF NOT EXISTS journal (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    utilisateur      TEXT,
    action           TEXT NOT NULL,
    details          TEXT,
    date             TEXT NOT NULL
);

-- Partage d'une alerte entre employés, avec accusé de réception (demande de l'encadrante)
CREATE TABLE IF NOT EXISTS partages (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    id_alerte        INTEGER NOT NULL REFERENCES alertes(id),
    expediteur       TEXT NOT NULL,
    type_fraude      TEXT NOT NULL,
    message          TEXT,
    date             TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS destinataires_partage (
    id_partage       INTEGER NOT NULL REFERENCES partages(id),
    destinataire     TEXT NOT NULL,
    statut           TEXT NOT NULL DEFAULT 'Envoyé' CHECK (statut IN ('Envoyé', 'Reçu', 'Pris en charge')),
    date_lecture     TEXT,
    PRIMARY KEY (id_partage, destinataire)
);

-- Version en ligne : scores du vrai modèle calculés à l'avance (backend/exporter_demo.py)
CREATE TABLE IF NOT EXISTS predictions_precalculees (
    id_transaction   INTEGER PRIMARY KEY,
    score            REAL NOT NULL,
    motifs           TEXT,                        -- JSON : motifs SHAP (si score assez élevé)
    version          TEXT
);

-- Paramètres configurables par l'administrateur
CREATE TABLE IF NOT EXISTS parametres (
    cle              TEXT PRIMARY KEY,
    valeur           TEXT NOT NULL,
    description      TEXT
);
"""

PARAMETRES_DEFAUT = {
    "seuil_alerte": ("0.2793", "Score à partir duquel une transaction est suspecte (niveau modéré)"),
    "seuil_eleve": ("0.9950", "Score à partir duquel le risque est élevé"),
    "vitesse_simulation": ("0.5", "Nombre d'heures (steps) simulées par seconde lors du rejeu"),
}


def maintenant():
    return datetime.now().isoformat(timespec="seconds")


def connexion(chemin=None):
    """Ouvre une connexion SQLite ; les lignes se lisent comme des dictionnaires."""
    conn = sqlite3.connect(chemin or CHEMIN_BASE, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def creer_tables(conn):
    conn.executescript(SCHEMA)
    for cle, (valeur, description) in PARAMETRES_DEFAUT.items():
        conn.execute("INSERT OR IGNORE INTO parametres (cle, valeur, description) VALUES (?, ?, ?)",
                     (cle, valeur, description))
    conn.commit()


def journaliser(conn, utilisateur, action, details=None):
    """Enregistre une opération importante dans le journal d'activité."""
    if details is not None and not isinstance(details, str):
        details = json.dumps(details, ensure_ascii=False)
    conn.execute("INSERT INTO journal (utilisateur, action, details, date) VALUES (?, ?, ?, ?)",
                 (utilisateur, action, details, maintenant()))
    conn.commit()
