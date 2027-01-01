"""
api.py – API web de la plateforme (FastAPI).

Étape 6 : authentification, profils Administrateur / Analyste, contrôle des accès,
gestion des utilisateurs, paramètres et journal d'activité.
Étape 7 : moteur de détection, simulation du flux de transactions, alertes en temps réel
(WebSocket).
Version 2 (demandes de l'encadrante) : profil Expert technique (page Modèle IA) et profil
Client (Espace client : confirmer ou contester une opération signalée).

Lancement : uvicorn backend.api:app --reload
Documentation interactive : http://127.0.0.1:8000/docs
"""
import asyncio
import json
from contextlib import asynccontextmanager
from typing import Annotated, Optional

from fastapi import Depends, FastAPI, File, HTTPException, Request, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel

from backend.base import connexion, creer_tables, journaliser
from backend.config import (ADMIN, ANALYSTE, BASE_INITIALE, CHEMIN_BASE, CLIENT, DOSSIER_SITE, EXPERT, MOTEUR,
                            ORIGINES_FRONTEND, PERSONNEL, ROLES)
from backend.securite import creer_jeton, lire_jeton
from backend import utilisateurs as svc
from backend import alertes as svc_alertes, transactions as svc_tx, statistiques as svc_stats
from backend.imports import importer_csv
from backend import assistant as svc_assistant, modele_ia as svc_modele
from backend.traitement import reinitialiser_analyses
from backend.temps_reel import Diffuseur, Simulation, etat_base


def _creer_moteur():
    if MOTEUR == "precalcule":                   # version en ligne (voir DEPLOIEMENT.md)
        from backend.moteur_precalcule import MoteurPrecalcule
        return MoteurPrecalcule()
    from backend.moteur import MoteurDetection   # import tardif : le modèle n'est chargé qu'au besoin
    return MoteurDetection()


diffuseur = Diffuseur()
simulation = Simulation(diffuseur, _creer_moteur)

@asynccontextmanager
async def cycle_de_vie(app):
    if BASE_INITIALE and not CHEMIN_BASE.exists():      # en ligne : on part d'une copie de la base de démo
        import shutil
        CHEMIN_BASE.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(BASE_INITIALE, CHEMIN_BASE)
    conn = connexion()
    creer_tables(conn)          # crée les tables si elles n'existent pas encore
    conn.close()
    yield
    await simulation.arreter()


app = FastAPI(title="Plateforme de détection des fraudes bancaires", version="1.0", lifespan=cycle_de_vie)
app.add_middleware(CORSMiddleware, allow_origins=ORIGINES_FRONTEND, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(Exception)
def erreur_interne(request: Request, exc: Exception):
    """Erreur imprévue : on renvoie son type et son message (utile pendant le développement)."""
    import traceback
    traceback.print_exception(type(exc), exc, exc.__traceback__)
    return JSONResponse(status_code=500, content={"detail": f"Erreur interne : {type(exc).__name__} : {exc}"})


@app.exception_handler(svc.ErreurMetier)
def erreur_metier(request: Request, exc: svc.ErreurMetier):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


# ---------------------------------------------------------------------------
# Dépendances : connexion à la base, utilisateur connecté, contrôle du rôle
# ---------------------------------------------------------------------------
def base():
    conn = connexion()
    try:
        yield conn
    finally:
        conn.close()


Base = Annotated[object, Depends(base)]
schema_jeton = OAuth2PasswordBearer(tokenUrl="/api/auth/connexion")


def utilisateur_courant(jeton: Annotated[str, Depends(schema_jeton)], conn: Base):
    contenu = lire_jeton(jeton)
    if contenu is None:
        raise HTTPException(401, "Session invalide ou expirée : veuillez vous reconnecter.")
    ligne = conn.execute("SELECT * FROM utilisateurs WHERE nom_utilisateur = ?", (contenu["sub"],)).fetchone()
    if ligne is None or ligne["actif"] != 1:
        raise HTTPException(401, "Compte inexistant ou désactivé.")
    return {"nom_utilisateur": ligne["nom_utilisateur"], "nom_complet": ligne["nom_complet"], "role": ligne["role"]}


def exiger_role(*roles):
    """Refuse l'accès (403) si l'utilisateur n'a pas l'un des rôles demandés, et le journalise."""
    def verifier(u: Annotated[dict, Depends(utilisateur_courant)], conn: Base, request: Request):
        if u["role"] not in roles:
            journaliser(conn, u["nom_utilisateur"], "Accès refusé",
                        {"ressource": request.url.path, "role": u["role"]})
            raise HTTPException(403, "Accès refusé : cette fonctionnalité est réservée au profil "
                                     + " / ".join(roles) + ".")
        return u
    return verifier


Connecte = Annotated[dict, Depends(exiger_role(*PERSONNEL))]     # employés de la banque
Admin = Annotated[dict, Depends(exiger_role(ADMIN))]
Expert = Annotated[dict, Depends(exiger_role(EXPERT))]
Enqueteur = Annotated[dict, Depends(exiger_role(ANALYSTE))]      # décide sur les alertes (séparation des rôles)
AdminOuExpert = Annotated[dict, Depends(exiger_role(ADMIN, EXPERT))]
ClientConnecte = Annotated[dict, Depends(exiger_role(CLIENT))]
Tous = Annotated[dict, Depends(exiger_role(*ROLES))]


# ---------------------------------------------------------------------------
# Authentification
# ---------------------------------------------------------------------------
@app.get("/api/sante")
def sante():
    return {"statut": "ok"}


@app.post("/api/auth/connexion")
def se_connecter(formulaire: Annotated[OAuth2PasswordRequestForm, Depends()], conn: Base):
    u = svc.authentifier(conn, formulaire.username, formulaire.password)
    if u is None:
        raise HTTPException(401, "Nom d'utilisateur ou mot de passe incorrect.")
    return {"access_token": creer_jeton(u["nom_utilisateur"], u["role"]), "token_type": "bearer",
            "utilisateur": u}


@app.get("/api/auth/moi")
def moi(u: Tous):
    return u


# ---------------------------------------------------------------------------
# Administration (profil Administrateur uniquement)
# ---------------------------------------------------------------------------
class NouvelUtilisateur(BaseModel):
    nom_utilisateur: str
    nom_complet: str
    mot_de_passe: str
    role: str


class ModificationUtilisateur(BaseModel):
    role: Optional[str] = None
    actif: Optional[bool] = None
    nom_complet: Optional[str] = None


class ModificationParametre(BaseModel):
    valeur: str


@app.get("/api/utilisateurs")
def lister_utilisateurs(u: Admin, conn: Base):
    return svc.lister_utilisateurs(conn)


@app.post("/api/utilisateurs", status_code=201)
def creer_utilisateur(donnees: NouvelUtilisateur, u: Admin, conn: Base):
    return svc.creer_utilisateur(conn, donnees.nom_utilisateur, donnees.nom_complet,
                                 donnees.mot_de_passe, donnees.role, par=u["nom_utilisateur"])


@app.patch("/api/utilisateurs/{id_utilisateur}")
def modifier_utilisateur(id_utilisateur: int, donnees: ModificationUtilisateur, u: Admin, conn: Base):
    return svc.modifier_utilisateur(conn, id_utilisateur, u["nom_utilisateur"],
                                    role=donnees.role, actif=donnees.actif, nom_complet=donnees.nom_complet)


@app.get("/api/parametres")
def lire_parametres(u: AdminOuExpert, conn: Base):
    return svc.lire_parametres(conn)


@app.put("/api/parametres/{cle}")
def modifier_parametre(cle: str, donnees: ModificationParametre, u: AdminOuExpert, conn: Base, request: Request):
    """Seuils du modèle : Expert technique ; vitesse de la simulation : Administrateur."""
    try:
        svc.verifier_droit_parametre(cle, u["role"])
    except svc.ErreurMetier as e:
        journaliser(conn, u["nom_utilisateur"], "Accès refusé", {"ressource": request.url.path, "role": u["role"]})
        raise HTTPException(403, str(e))
    return svc.modifier_parametre(conn, cle, donnees.valeur, u["nom_utilisateur"])


@app.get("/api/journal")
def lire_journal(u: Admin, conn: Base, limite: int = 100):
    return svc.lire_journal(conn, min(limite, 1000))


@app.get("/api/imports")
def lister_imports(u: Admin, conn: Base):
    return [dict(l) for l in conn.execute("SELECT * FROM imports ORDER BY id DESC")]


# ---------------------------------------------------------------------------
# Résumé (les deux profils)
# ---------------------------------------------------------------------------
@app.get("/api/statistiques/resume")
def resume(u: Connecte, conn: Base):
    compter = lambda sql: conn.execute(sql).fetchone()[0]
    return {
        "transactions": compter("SELECT COUNT(*) FROM transactions"),
        "transactions_analysees": compter("SELECT COUNT(*) FROM transactions WHERE traitee = 1"),
        "alertes": compter("SELECT COUNT(*) FROM alertes"),
        "alertes_en_attente": compter("SELECT COUNT(*) FROM alertes WHERE statut IN ('Nouvelle', 'En cours d''analyse')"),
        "structures": compter("SELECT COUNT(*) FROM structures"),
    }


# ---------------------------------------------------------------------------
# Étape 7 – Simulation du flux, alertes en temps réel
# ---------------------------------------------------------------------------
@app.get("/api/simulation/etat")
def etat_simulation(u: Connecte, conn: Base):
    return {"en_cours": simulation.en_cours, **etat_base(conn)}


@app.post("/api/simulation/demarrer")
async def demarrer_simulation(u: Admin, conn: Base):
    await simulation.demarrer()
    journaliser(conn, u["nom_utilisateur"], "Démarrage de la simulation")
    return {"en_cours": True}


@app.post("/api/simulation/arreter")
async def arreter_simulation(u: Admin, conn: Base):
    await simulation.arreter()
    journaliser(conn, u["nom_utilisateur"], "Arrêt de la simulation")
    return {"en_cours": False}


@app.post("/api/simulation/preanalyser")
async def preanalyser(jusqu_au_step: int, u: Admin):
    """Analyse d'un coup les premières heures, pour disposer d'un historique avant la démonstration."""
    if simulation.en_cours:
        raise HTTPException(409, "Arrêter d'abord la simulation en cours.")
    return await asyncio.to_thread(simulation.preanalyser, jusqu_au_step, u["nom_utilisateur"])


@app.websocket("/ws")
async def websocket_alertes(ws: WebSocket, jeton: str = ""):
    """Canal temps réel. Le navigateur se connecte avec ws://.../ws?jeton=<jeton de connexion>."""
    contenu = lire_jeton(jeton)
    if contenu is None:
        await ws.close(code=1008)      # 1008 = connexion refusée (politique)
        return
    await ws.accept()
    diffuseur.ajouter(ws, contenu["sub"], contenu.get("role"))
    await ws.send_json({"type": "bienvenue", "utilisateur": contenu["sub"]})
    try:
        while True:
            await ws.receive_text()     # garde la connexion ouverte
    except WebSocketDisconnect:
        diffuseur.retirer(ws)


@app.post("/api/simulation/reinitialiser")
async def reinitialiser(u: Admin, conn: Base):
    """Efface toutes les analyses et alertes pour rejouer la simulation depuis le début."""
    if simulation.en_cours:
        raise HTTPException(409, "Arrêter d'abord la simulation en cours.")
    await asyncio.to_thread(reinitialiser_analyses, conn)
    journaliser(conn, u["nom_utilisateur"], "Réinitialisation des analyses")
    return etat_base(conn)


# ---------------------------------------------------------------------------
# Étape 8 – Alertes : consultation, traitement, historique, partage
# ---------------------------------------------------------------------------
class ChangementStatut(BaseModel):
    statut: str
    commentaire: Optional[str] = None


class Commentaire(BaseModel):
    texte: str


class Partage(BaseModel):
    destinataires: list[str]
    type_fraude: str
    message: Optional[str] = None


class AccuseReception(BaseModel):
    statut: str      # « Reçu » ou « Pris en charge »


@app.get("/api/alertes")
def lister_alertes(u: Connecte, conn: Base, statut: Optional[str] = None, niveau: Optional[str] = None,
                   compte: Optional[str] = None, date_debut: Optional[str] = None, date_fin: Optional[str] = None,
                   page: int = 1, taille: int = 50):
    return svc_alertes.lister_alertes(conn, statut, niveau, compte, date_debut, date_fin, page, taille)


@app.get("/api/alertes/types-de-fraude")
def types_de_fraude(u: Connecte):
    return list(svc_alertes.TYPES_FRAUDE)


@app.get("/api/alertes/{id_alerte}")
def detail_alerte(id_alerte: int, u: Connecte, conn: Base):
    return svc_alertes.detail_alerte(conn, id_alerte)


@app.post("/api/alertes/{id_alerte}/statut")
def changer_statut(id_alerte: int, donnees: ChangementStatut, u: Enqueteur, conn: Base):
    return svc_alertes.changer_statut(conn, id_alerte, donnees.statut, u["nom_utilisateur"], donnees.commentaire)


@app.post("/api/alertes/{id_alerte}/commentaires")
def commenter(id_alerte: int, donnees: Commentaire, u: Enqueteur, conn: Base):
    return svc_alertes.commenter(conn, id_alerte, u["nom_utilisateur"], donnees.texte)


@app.post("/api/alertes/{id_alerte}/partages", status_code=201)
async def partager(id_alerte: int, donnees: Partage, u: Enqueteur, conn: Base):
    partage = svc_alertes.partager(conn, id_alerte, u["nom_utilisateur"], donnees.destinataires,
                                   donnees.type_fraude, donnees.message)
    # notification instantanée aux seuls destinataires
    await diffuseur.envoyer_a([d["destinataire"] for d in partage["destinataires"]],
                              {"type": "partage", "partage": partage})
    return partage


@app.get("/api/partages")
def mes_partages(u: Enqueteur, conn: Base):
    return svc_alertes.mes_partages(conn, u["nom_utilisateur"])


@app.post("/api/partages/{id_partage}/accuse")
async def accuser_reception(id_partage: int, donnees: AccuseReception, u: Enqueteur, conn: Base):
    partage = svc_alertes.accuser_reception(conn, id_partage, u["nom_utilisateur"], donnees.statut)
    await diffuseur.envoyer_a([partage["expediteur"]], {"type": "accuse_reception", "partage": partage})
    return partage


@app.get("/api/collegues")
def collegues(u: Enqueteur, conn: Base):
    """Analystes actifs à qui partager une alerte (ni l'administrateur, ni l'expert, ni les clients)."""
    return [dict(r) for r in conn.execute(
        "SELECT nom_utilisateur, nom_complet, role FROM utilisateurs WHERE actif = 1 AND role = ? AND nom_utilisateur != ?",
        (ANALYSTE, u["nom_utilisateur"]))]


# ---------------------------------------------------------------------------
# Étape 8 – Transactions, comptes, graphe, analyse temporelle, tableau de bord
# ---------------------------------------------------------------------------
@app.get("/api/transactions")
def rechercher_transactions(u: Connecte, conn: Base, compte: Optional[str] = None, type: Optional[str] = None,
                            niveau: Optional[str] = None, suspectes: bool = False,
                            montant_min: Optional[float] = None, montant_max: Optional[float] = None,
                            date_debut: Optional[str] = None, date_fin: Optional[str] = None,
                            tri: str = "date", ordre: str = "desc", page: int = 1, taille: int = 50):
    return svc_tx.rechercher(conn, compte, type, niveau, suspectes, montant_min, montant_max,
                             date_debut, date_fin, tri, ordre, page, taille)


@app.get("/api/transactions/{id_transaction}")
def detail_transaction(id_transaction: int, u: Connecte, conn: Base):
    return svc_tx.detail_transaction(conn, id_transaction)


@app.get("/api/comptes/{id_compte}")
def profil_compte(id_compte: str, u: Connecte, conn: Base):
    return svc_tx.profil_compte(conn, id_compte)


@app.get("/api/comptes-actifs")
def comptes_actifs(u: Connecte, conn: Base):
    return svc_stats.comptes_actifs(conn)


@app.get("/api/graphe/{id_compte}")
def graphe(id_compte: str, u: Connecte, conn: Base, profondeur: int = 1):
    return svc_tx.graphe(conn, id_compte, profondeur)


@app.get("/api/analyse-temporelle")
def analyse_temporelle(u: Connecte, conn: Base, granularite: str = "heure", compte: Optional[str] = None,
                       date_debut: Optional[str] = None, date_fin: Optional[str] = None,
                       type: Optional[str] = None):
    return svc_stats.analyse_temporelle(conn, granularite, compte or None, date_debut, date_fin, type or None)


@app.get("/api/statistiques/tableau-de-bord")
def tableau_de_bord(u: Connecte, conn: Base):
    return svc_stats.tableau_de_bord(conn)


@app.get("/api/statistiques/evaluation")
def evaluation(u: Expert, conn: Base):
    return svc_stats.evaluation(conn)


# ---------------------------------------------------------------------------
# Version 2 – Page « Modèle IA » (Expert technique)
# ---------------------------------------------------------------------------
@app.get("/api/modele")
def rapport_modele(u: Expert, conn: Base):
    """Entraînement, comparaison des modèles, choix des métriques, modèle final, SHAP, assistant."""
    return svc_modele.rapport(conn)


# ---------------------------------------------------------------------------
# Version 2 – Espace client (profil Client : son compte uniquement)
# ---------------------------------------------------------------------------
class ReponseClient(BaseModel):
    reponse: str                 # « Reconnue » (c'est moi) ou « Contestée » (ce n'est pas moi)
    commentaire: Optional[str] = None


@app.get("/api/client/operations")
def operations_client(u: ClientConnecte, conn: Base):
    # l'identifiant du compte vient du JETON, jamais d'un paramètre : le client ne peut pas lire un autre compte
    return svc_alertes.alertes_du_client(conn, u["nom_utilisateur"])


@app.post("/api/client/alertes/{id_alerte}/reponse")
async def repondre_client(id_alerte: int, donnees: ReponseClient, u: ClientConnecte, conn: Base):
    r = svc_alertes.repondre_client(conn, id_alerte, u["nom_utilisateur"], donnees.reponse, donnees.commentaire)
    await diffuseur.diffuser({"type": "reponse_client", "reponse": r})     # aux employés seulement
    return r


# ---------------------------------------------------------------------------
# Étape 8 – Import d'un fichier de transactions (Administrateur)
# ---------------------------------------------------------------------------
@app.post("/api/imports", status_code=201)
async def importer(u: Admin, conn: Base, fichier: UploadFile = File(...)):
    contenu = await fichier.read()
    return await asyncio.to_thread(importer_csv, conn, contenu, fichier.filename, u["nom_utilisateur"])


# ---------------------------------------------------------------------------
# Étape 9 – Assistant conversationnel
# ---------------------------------------------------------------------------
class Question(BaseModel):
    question: str
    historique: list[dict] = []


@app.post("/api/assistant")
async def poser_question(donnees: Question, u: Connecte, conn: Base):
    return await asyncio.to_thread(svc_assistant.repondre, conn, donnees.question, u, None, donnees.historique)


@app.get("/api/assistant/conversations")
def mes_conversations(u: Connecte, conn: Base):
    return svc_assistant.historique_conversations(conn, u["nom_utilisateur"])


# ---------------------------------------------------------------------------
# Site React compilé (npm run build) : servi par la même adresse que l'API (déploiement en ligne).
# En développement, le site est servi par Vite (port 5173) et ce dossier n'existe pas.
# ---------------------------------------------------------------------------
if DOSSIER_SITE.exists():
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=DOSSIER_SITE, html=True), name="site")
