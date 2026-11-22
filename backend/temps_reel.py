"""
temps_reel.py – Simulation du flux de transactions et diffusion des alertes en temps réel.

Cahier des charges : alertes affichées en temps réel (consigne de l'encadrante : WebSocket),
scénarios 2 et 5.

Principe : les transactions de la période de test sont « rejouées » dans l'ordre des heures
(steps). Pour chaque heure, le moteur analyse les transactions, crée les alertes, puis elles
sont envoyées immédiatement à tous les navigateurs connectés par WebSocket.
La progression est déduite de la base (première heure encore non traitée) : on peut arrêter
et reprendre la simulation à tout moment.
"""
import asyncio

from backend.base import connexion, journaliser
from backend.traitement import analyser_step


class Diffuseur:
    """Garde la liste des navigateurs connectés (par utilisateur) et leur envoie les messages."""

    def __init__(self):
        self.connexions = {}          # ws -> nom d'utilisateur

    def ajouter(self, ws, utilisateur=None):
        self.connexions[ws] = utilisateur

    def retirer(self, ws):
        self.connexions.pop(ws, None)

    async def _envoyer(self, ws, message):
        try:
            await ws.send_json(message)
        except Exception:
            self.retirer(ws)

    async def diffuser(self, message):
        """À tous les utilisateurs connectés (nouvelles alertes)."""
        for ws in list(self.connexions):
            await self._envoyer(ws, message)

    async def envoyer_a(self, utilisateurs, message):
        """Seulement à certains utilisateurs (partage d'une alerte)."""
        for ws, nom in list(self.connexions.items()):
            if nom in utilisateurs:
                await self._envoyer(ws, message)


def etat_base(conn):
    prochain = conn.execute("SELECT MIN(step) FROM transactions WHERE traitee = 0").fetchone()[0]
    dernier = conn.execute("SELECT MAX(step) FROM transactions").fetchone()[0]
    restantes = conn.execute("SELECT COUNT(*) FROM transactions WHERE traitee = 0").fetchone()[0]
    date = None
    if prochain is not None:
        date = conn.execute("SELECT date_heure FROM transactions WHERE step = ? LIMIT 1", (prochain,)).fetchone()[0]
    return {"prochain_step": prochain, "dernier_step": dernier, "date_heure_simulee": date,
            "transactions_restantes": restantes}


class Simulation:
    def __init__(self, diffuseur, fabrique_moteur):
        self.diffuseur = diffuseur
        self.fabrique_moteur = fabrique_moteur   # fonction qui crée le moteur (remplaçable dans les tests)
        self.moteur = None
        self.tache = None

    @property
    def en_cours(self):
        return self.tache is not None and not self.tache.done()

    def _moteur(self):
        if self.moteur is None:
            self.moteur = self.fabrique_moteur()   # chargement du modèle (quelques secondes)
        return self.moteur

    def _traiter_un_step(self):
        """Analyse la prochaine heure non traitée (exécuté dans un fil séparé)."""
        conn = connexion()
        try:
            etat = etat_base(conn)
            if etat["prochain_step"] is None:
                return None
            nb, alertes = analyser_step(conn, self._moteur(), etat["prochain_step"])
            return {"step": etat["prochain_step"], "date_heure": etat["date_heure_simulee"],
                    "transactions": nb, "alertes": alertes}
        finally:
            conn.close()

    def preanalyser(self, jusqu_au_step, utilisateur):
        """Analyse d'un coup les heures jusqu'à `jusqu_au_step` (historique pour la démonstration)."""
        total_tx, total_alertes = 0, 0
        while True:
            conn = connexion()
            prochain = etat_base(conn)["prochain_step"]
            conn.close()
            if prochain is None or prochain > jusqu_au_step:
                break
            r = self._traiter_un_step()
            total_tx += r["transactions"]
            total_alertes += len(r["alertes"])
        conn = connexion()
        journaliser(conn, utilisateur, "Pré-analyse", {"jusqu_au_step": jusqu_au_step,
                                                        "transactions": total_tx, "alertes": total_alertes})
        conn.close()
        return {"transactions_analysees": total_tx, "alertes_creees": total_alertes}

    async def _boucle(self):
        while True:
            resultat = await asyncio.to_thread(self._traiter_un_step)
            if resultat is None:
                await self.diffuseur.diffuser({"type": "fin_simulation"})
                return
            await self.diffuseur.diffuser({"type": "step", "step": resultat["step"],
                                           "date_heure": resultat["date_heure"],
                                           "transactions": resultat["transactions"],
                                           "nb_alertes": len(resultat["alertes"])})
            for alerte in resultat["alertes"]:
                await self.diffuseur.diffuser({"type": "alerte", "alerte": alerte})
            conn = connexion()
            vitesse = float(conn.execute("SELECT valeur FROM parametres WHERE cle = 'vitesse_simulation'").fetchone()[0])
            conn.close()
            await asyncio.sleep(1 / max(vitesse, 0.01))

    async def demarrer(self):
        if not self.en_cours:
            self.tache = asyncio.create_task(self._boucle())

    async def arreter(self):
        if self.en_cours:
            self.tache.cancel()
            try:
                await self.tache
            except asyncio.CancelledError:
                pass
        self.tache = None
