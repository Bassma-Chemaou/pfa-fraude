// api.js – Communication avec le backend (API REST + WebSocket) et petites fonctions d'affichage.

const CLE_JETON = "pfa_jeton";

export function lireJeton() {
  try { return sessionStorage.getItem(CLE_JETON); } catch { return null; }
}
function ecrireJeton(jeton) {
  try { jeton ? sessionStorage.setItem(CLE_JETON, jeton) : sessionStorage.removeItem(CLE_JETON); } catch { /* ignoré */ }
}

// Appel à l'API : ajoute le jeton, renvoie le JSON, transforme les erreurs en messages lisibles.
export async function api(chemin, { methode = "GET", corps, fichier } = {}) {
  const entetes = {};
  const jeton = lireJeton();
  if (jeton) entetes.Authorization = `Bearer ${jeton}`;
  let body;
  if (fichier) {
    body = new FormData();
    body.append("fichier", fichier);
  } else if (corps !== undefined) {
    entetes["Content-Type"] = "application/json";
    body = JSON.stringify(corps);
  }
  const reponse = await fetch(chemin, { method: methode, headers: entetes, body });
  if (reponse.status === 401 && chemin !== "/api/auth/connexion") {
    ecrireJeton(null);
    window.dispatchEvent(new Event("deconnexion"));
  }
  const contenu = await reponse.json().catch(() => ({}));
  if (!reponse.ok) {
    const detail = Array.isArray(contenu.detail) ? contenu.detail.map((d) => d.msg).join(", ") : contenu.detail;
    throw new Error(detail || `Erreur ${reponse.status}`);
  }
  return contenu;
}

export async function seConnecter(nom, motDePasse) {
  const reponse = await fetch("/api/auth/connexion", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body: new URLSearchParams({ username: nom, password: motDePasse }),
  });
  const contenu = await reponse.json().catch(() => ({}));
  if (!reponse.ok) throw new Error(contenu.detail || "Connexion impossible");
  ecrireJeton(contenu.access_token);
  return contenu.utilisateur;
}

export function seDeconnecter() {
  ecrireJeton(null);
}

// Canal temps réel : se reconnecte automatiquement si la connexion est coupée.
export function ouvrirTempsReel(surMessage, surEtat) {
  let ws, ferme = false, attente;
  const ouvrir = () => {
    const protocole = location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${protocole}://${location.host}/ws?jeton=${encodeURIComponent(lireJeton() || "")}`);
    ws.onopen = () => surEtat?.(true);
    ws.onmessage = (e) => { try { surMessage(JSON.parse(e.data)); } catch { /* message ignoré */ } };
    ws.onclose = () => {
      surEtat?.(false);
      if (!ferme && lireJeton()) attente = setTimeout(ouvrir, 3000);
    };
  };
  ouvrir();
  return () => { ferme = true; clearTimeout(attente); ws?.close(); };
}

// ---------------------------------------------------------------------------
// Formats d'affichage
// ---------------------------------------------------------------------------
const nombre = new Intl.NumberFormat("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const entier = new Intl.NumberFormat("fr-FR");

export const montant = (v) => (v === null || v === undefined ? "—" : `${nombre.format(v)} DH`);
export const nb = (v) => (v === null || v === undefined ? "—" : entier.format(v));
export const score = (v) => (v === null || v === undefined ? "—" : v.toFixed(3).replace(".", ","));
export function date(iso) {
  if (!iso) return "—";
  const [j, h] = iso.split("T");
  const [a, m, d] = j.split("-");
  return `${d}/${m}/${a}${h ? " " + h.slice(0, 5) : ""}`;
}

// Cycle de vie d'une alerte (identique au backend)
export const TRANSITIONS = {
  "Nouvelle": ["En cours d'analyse", "Confirmée", "Rejetée"],
  "En cours d'analyse": ["Confirmée", "Rejetée"],
  "Confirmée": ["Clôturée"],
  "Rejetée": ["Clôturée"],
  "Clôturée": [],
};
export const STATUTS = Object.keys(TRANSITIONS);
export const NIVEAUX = ["Élevé", "Modéré", "Faible"];
export const TYPES = ["TRANSFER", "CASH_OUT", "CASH_IN", "PAYMENT", "DEBIT"];
