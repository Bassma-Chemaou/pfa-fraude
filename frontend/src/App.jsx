// App.jsx – Structure de l'application : connexion, menu selon le profil, guide de page,
// navigation, temps réel et notifications à l'écran.
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, lireJeton, ouvrirTempsReel, seDeconnecter, date, montant } from "./api";
import { GUIDES } from "./guides";
import Connexion from "./pages/Connexion";
import { Guide } from "./composants/Elements";
import { Alerte, Banque, Courbe, Echange, Etincelle, Message, Puce, Reglages, Reseau, Tableau } from "./composants/Icones";
import TableauDeBord from "./pages/TableauDeBord";
import Alertes from "./pages/Alertes";
import Investigation from "./pages/Investigation";
import Transactions from "./pages/Transactions";
import Graphe from "./pages/Graphe";
import AnalyseTemporelle from "./pages/AnalyseTemporelle";
import Assistant from "./pages/Assistant";
import Partages from "./pages/Partages";
import Administration from "./pages/Administration";
import ModeleIA from "./pages/ModeleIA";
import EspaceClient from "./pages/EspaceClient";

const Contexte = createContext(null);
export const useApp = () => useContext(Contexte);

export const ROLES = { ADMIN: "Administrateur", ANALYSTE: "Analyste", EXPERT: "Expert technique", CLIENT: "Client" };

// Navigation très simple par l'adresse : #/alertes/12 -> ["alertes", "12"]
function useRoute(defaut) {
  const lire = () => (location.hash.replace(/^#\/?/, "") || defaut).split("/").map(decodeURIComponent);
  const [route, setRoute] = useState(lire);
  useEffect(() => {
    const changer = () => setRoute(lire());
    window.addEventListener("hashchange", changer);
    return () => window.removeEventListener("hashchange", changer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return route;
}
export const aller = (chemin) => { location.hash = `#/${chemin}`; };

// Chaque profil a ses pages (séparation des rôles) :
//   Analyste         -> l'enquête : alertes, transactions, graphe, analyse temporelle, assistant, partages
//   Expert technique -> le modèle : tableau de bord, Modèle IA, assistant
//   Administrateur   -> la plateforme : tableau de bord, administration (simulation, comptes, import, journal)
//                       + alertes et transactions EN CONSULTATION SEULE, pour suivre l'effet de la simulation
const PAGES = {
  [ROLES.ANALYSTE]: ["tableau-de-bord", "alertes", "transactions", "graphe", "temps", "assistant", "partages"],
  [ROLES.EXPERT]: ["tableau-de-bord", "modele", "assistant"],
  [ROLES.ADMIN]: ["tableau-de-bord", "alertes", "transactions", "admin"],
};
const ENQUETE = [ROLES.ANALYSTE];
const SUIVI = [ROLES.ANALYSTE, ROLES.ADMIN];      // voient les alertes et les transactions
const MENU = [
  { groupe: "Surveillance" },
  { route: "tableau-de-bord", libelle: "Tableau de bord", icone: <Tableau /> },
  { route: "alertes", libelle: "Alertes", icone: <Alerte />, roles: SUIVI },
  { route: "transactions", libelle: "Transactions", icone: <Echange />, roles: SUIVI },
  { groupe: "Analyse", roles: [ROLES.ANALYSTE, ROLES.EXPERT] },
  { route: "graphe", libelle: "Graphe transactionnel", icone: <Reseau />, roles: ENQUETE },
  { route: "temps", libelle: "Analyse temporelle", icone: <Courbe />, roles: ENQUETE },
  { route: "assistant", libelle: "Assistant IA", icone: <Etincelle />, roles: [ROLES.ANALYSTE, ROLES.EXPERT] },
  { route: "partages", libelle: "Partages", icone: <Message />, roles: ENQUETE },
  { groupe: "Expertise", roles: [ROLES.EXPERT] },
  { route: "modele", libelle: "Modèle IA", icone: <Puce />, roles: [ROLES.EXPERT] },
  { groupe: "Administration", roles: [ROLES.ADMIN] },
  { route: "admin", libelle: "Administration", icone: <Reglages />, roles: [ROLES.ADMIN] },
];

const initiales = (nom) => (nom || "?").split(/\s+/).map((m) => m[0]).join("").slice(0, 2).toUpperCase();

export default function App() {
  const [utilisateur, setUtilisateur] = useState(null);
  const [verification, setVerification] = useState(true);
  const estClient = utilisateur?.role === ROLES.CLIENT;
  const route = useRoute(estClient ? "client" : "tableau-de-bord");

  // Flux temps réel partagé par toutes les pages
  const [enDirect, setEnDirect] = useState(false);
  const [alertesDirect, setAlertesDirect] = useState([]);
  const [horloge, setHorloge] = useState(null);       // dernière heure simulée analysée
  const [nouvelles, setNouvelles] = useState(0);
  const [partagesNonLus, setPartagesNonLus] = useState(0);
  const [reponsesClients, setReponsesClients] = useState(0);   // change à chaque réponse reçue
  const [toasts, setToasts] = useState([]);
  const [conversation, setConversation] = useState([]); // gardée quand on change de page

  const notifier = useCallback((texte, type = "info", lien) => {
    const id = Math.random();
    setToasts((t) => [...t.slice(-3), { id, texte, type, lien }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 6000);
  }, []);

  // Session déjà ouverte ?
  useEffect(() => {
    if (!lireJeton()) { setVerification(false); return; }
    api("/api/auth/moi").then(setUtilisateur).catch(() => {}).finally(() => setVerification(false));
  }, []);

  useEffect(() => {
    const deco = () => setUtilisateur(null);
    window.addEventListener("deconnexion", deco);
    return () => window.removeEventListener("deconnexion", deco);
  }, []);

  // Connexion WebSocket une fois l'utilisateur connecté
  useEffect(() => {
    if (!utilisateur) return;
    if (utilisateur.role === ROLES.ANALYSTE) {
      api("/api/partages").then((p) => setPartagesNonLus(p.recus.filter((x) => x.statut === "Envoyé").length)).catch(() => {});
    }
    return ouvrirTempsReel((m) => {
      if (m.type === "step") setHorloge({ step: m.step, date_heure: m.date_heure, transactions: m.transactions });
      if (m.type === "alerte") {
        setAlertesDirect((a) => [{ ...m.alerte, recue: Date.now() }, ...a].slice(0, 50));
        setNouvelles((n) => n + 1);
        if (m.alerte.niveau === "Élevé") {
          notifier(`Alerte ${m.alerte.id} – risque élevé : ${m.alerte.type} de ${montant(m.alerte.montant)}`, "danger",
                   utilisateur.role === ROLES.EXPERT ? undefined : `alertes/${m.alerte.id}`);
        }
      }
      if (m.type === "reponse_client") {
        setReponsesClients((n) => n + 1);
        notifier(`Le client ${m.reponse.id_compte} a répondu « ${m.reponse.libelle} » (alerte ${m.reponse.id_alerte})`,
                 m.reponse.reponse === "Contestée" ? "danger" : "succes",
                 utilisateur.role === ROLES.EXPERT ? undefined : `alertes/${m.reponse.id_alerte}`);
      }
      if (m.type === "operation_a_verifier") {
        setReponsesClients((n) => n + 1);
        notifier(`Nouvelle opération à vérifier : ${m.type_operation} de ${montant(m.montant)}`, "info", "client");
      }
      if (m.type === "partage") {
        setPartagesNonLus((n) => n + 1);
        notifier(`${m.partage.expediteur} vous a partagé l'alerte ${m.partage.id_alerte} (${m.partage.type_fraude})`,
                 "info", "partages");
      }
      if (m.type === "accuse_reception") {
        const etats = m.partage.destinataires.map((d) => `${d.destinataire} : ${d.statut}`).join(", ");
        notifier(`Accusé de réception (alerte ${m.partage.id_alerte}) – ${etats}`, "succes");
      }
      if (m.type === "fin_simulation") notifier("Simulation terminée : toutes les transactions ont été analysées.", "succes");
    }, setEnDirect);
  }, [utilisateur, notifier]);

  if (verification) return <div className="ecran-centre">Chargement…</div>;
  if (!utilisateur) return <Connexion surConnexion={(u) => { setUtilisateur(u); location.hash = u.role === ROLES.CLIENT ? "#/client" : "#/tableau-de-bord"; }} />;

  const estAdmin = utilisateur.role === ROLES.ADMIN;
  const estExpert = utilisateur.role === ROLES.EXPERT;
  const enqueteur = utilisateur.role === ROLES.ANALYSTE;      // seul l'analyste décide sur les alertes
  const voitAlertes = SUIVI.includes(utilisateur.role);      // l'administrateur consulte les alertes
  const contexte = { utilisateur, estAdmin, estExpert, estClient, enqueteur, voitAlertes, notifier, alertesDirect, horloge, enDirect,
                     nouvelles, setNouvelles, setPartagesNonLus, conversation, setConversation, reponsesClients };
  const [page, ...parametres] = route;
  const deconnecter = () => { seDeconnecter(); setUtilisateur(null); location.hash = ""; };

  // ----- Profil Client : son espace uniquement -----
  if (estClient) {
    return (
      <Contexte.Provider value={contexte}>
        <div className="application">
          <div className="principal">
            <header className="barre-haut">
              <div className="espace"><span className="logo-icone" style={{ width: 30, height: 30, display: "inline-grid", verticalAlign: "middle", marginRight: 10 }}><Banque /></span>
                Espace client sécurisé</div>
              <div className={`etat-direct ${enDirect ? "actif" : ""}`}><span className="point" /> {enDirect ? "Connecté" : "Hors ligne"}</div>
              <button onClick={deconnecter}>Déconnexion</button>
              <Guide guide={GUIDES.client} />
            </header>
            <main className="contenu">
              <div className="espace-client">
                <EspaceClient />
              </div>
            </main>
          </div>
          <Toasts toasts={toasts} />
        </div>
      </Contexte.Provider>
    );
  }

  // ----- Employés -----
  const autorise = (e) => !e.roles || e.roles.includes(utilisateur.role);
  let contenu, cleGuide = page;
  if (!(PAGES[utilisateur.role] || []).includes(page)) {
    contenu = <div className="message erreur">Cette page n'est pas disponible pour le profil {utilisateur.role}.</div>;
    cleGuide = null;
  } else if (page === "tableau-de-bord") contenu = <TableauDeBord />;
  else if (page === "alertes" && parametres[0]) { contenu = <Investigation id={+parametres[0]} />; cleGuide = "investigation"; }
  else if (page === "alertes") contenu = <Alertes />;
  else if (page === "transactions") contenu = <Transactions idOuvert={parametres[0] ? +parametres[0] : null} />;
  else if (page === "graphe") contenu = <Graphe compte={parametres[0] || ""} />;
  else if (page === "temps") contenu = <AnalyseTemporelle compteInitial={parametres[0] || ""} />;
  else if (page === "assistant") contenu = <Assistant />;
  else if (page === "partages") contenu = <Partages />;
  else if (page === "admin" && estAdmin) contenu = <Administration />;
  else if (page === "modele" && estExpert) contenu = <ModeleIA />;
  else if (page === "admin" || page === "modele") {
    contenu = <div className="message erreur">Accès refusé : page réservée au profil {page === "admin" ? ROLES.ADMIN : ROLES.EXPERT}.</div>;
    cleGuide = null;
  } else { contenu = <div className="vide">Page introuvable.</div>; cleGuide = null; }

  return (
    <Contexte.Provider value={contexte}>
      <div className="application">
        <aside className="menu">
          <div className="logo">
            <span className="logo-icone"><Banque /></span>
            <div><strong>FraudGuard</strong><small>Centre d'investigation financière</small></div>
          </div>
          <nav>
            {MENU.filter(autorise).map((m) => m.groupe ? <div key={m.groupe} className="menu-groupe">{m.groupe}</div> : (
              <a key={m.route} href={`#/${m.route}`} className={page === m.route ? "actif" : ""}
                 onClick={() => m.route === "alertes" && setNouvelles(0)}>
                <span className="menu-icone">{m.icone}</span><span>{m.libelle}</span>
                {m.route === "alertes" && nouvelles > 0 && <span className="pastille">{nouvelles > 99 ? "99+" : nouvelles}</span>}
                {m.route === "partages" && partagesNonLus > 0 && <span className="pastille or">{partagesNonLus}</span>}
              </a>
            ))}
          </nav>
          <div className="menu-utilisateur">
            <div className="avatar">{initiales(utilisateur.nom_complet)}</div>
            <div><strong>{utilisateur.nom_complet}</strong><span className="role-badge">{utilisateur.role}</span></div>
            <button onClick={deconnecter}>Déconnexion</button>
          </div>
        </aside>
        <div className="principal">
          <header className="barre-haut">
            <div className={`etat-direct ${enDirect ? "actif" : ""}`}>
              <span className="point" /> {enDirect ? "Temps réel connecté" : "Temps réel déconnecté"}
            </div>
            <div className="horloge">
              {horloge ? <>Heure simulée <strong>{date(horloge.date_heure)}</strong> · {horloge.transactions.toLocaleString("fr-FR")} transactions analysées</>
                       : "Simulation à l'arrêt"}
            </div>
            {cleGuide && <Guide guide={GUIDES[cleGuide]} />}
          </header>
          <main className="contenu">
            {contenu}
          </main>
        </div>
        <Toasts toasts={toasts} />
      </div>
    </Contexte.Provider>
  );
}

function Toasts({ toasts }) {
  return (
    <div className="toasts">
      {toasts.map((t) => (
        <div key={t.id} className={`toast ${t.type}`} onClick={() => t.lien && aller(t.lien)}>{t.texte}</div>
      ))}
    </div>
  );
}
