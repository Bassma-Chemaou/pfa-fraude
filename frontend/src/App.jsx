// App.jsx – Structure de l'application : connexion, menu, navigation, temps réel et notifications.
import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api, lireJeton, ouvrirTempsReel, seDeconnecter, date, montant } from "./api";
import Connexion from "./pages/Connexion";
import { Banque } from "./composants/Icones";
import TableauDeBord from "./pages/TableauDeBord";
import Alertes from "./pages/Alertes";
import Investigation from "./pages/Investigation";
import Transactions from "./pages/Transactions";
import Graphe from "./pages/Graphe";
import AnalyseTemporelle from "./pages/AnalyseTemporelle";
import Assistant from "./pages/Assistant";
import Partages from "./pages/Partages";
import Administration from "./pages/Administration";

const Contexte = createContext(null);
export const useApp = () => useContext(Contexte);

// Navigation très simple par l'adresse : #/alertes/12 -> ["alertes", "12"]
function useRoute() {
  const lire = () => (location.hash.replace(/^#\/?/, "") || "tableau-de-bord").split("/").map(decodeURIComponent);
  const [route, setRoute] = useState(lire);
  useEffect(() => {
    const changer = () => setRoute(lire());
    window.addEventListener("hashchange", changer);
    return () => window.removeEventListener("hashchange", changer);
  }, []);
  return route;
}
export const aller = (chemin) => { location.hash = `#/${chemin}`; };

const MENU = [
  { route: "tableau-de-bord", libelle: "Tableau de bord", icone: "▦" },
  { route: "alertes", libelle: "Alertes", icone: "⚠" },
  { route: "transactions", libelle: "Transactions", icone: "⇄" },
  { route: "graphe", libelle: "Graphe transactionnel", icone: "⋔" },
  { route: "temps", libelle: "Analyse temporelle", icone: "◷" },
  { route: "assistant", libelle: "Assistant", icone: "✦" },
  { route: "partages", libelle: "Partages", icone: "✉" },
  { route: "admin", libelle: "Administration", icone: "⚙", admin: true },
];

export default function App() {
  const [utilisateur, setUtilisateur] = useState(null);
  const [verification, setVerification] = useState(true);
  const route = useRoute();

  // Flux temps réel partagé par toutes les pages
  const [enDirect, setEnDirect] = useState(false);
  const [alertesDirect, setAlertesDirect] = useState([]);
  const [horloge, setHorloge] = useState(null);       // dernière heure simulée analysée
  const [nouvelles, setNouvelles] = useState(0);
  const [partagesNonLus, setPartagesNonLus] = useState(0);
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
    api("/api/partages").then((p) => setPartagesNonLus(p.recus.filter((x) => x.statut === "Envoyé").length)).catch(() => {});
    return ouvrirTempsReel((m) => {
      if (m.type === "step") setHorloge({ step: m.step, date_heure: m.date_heure, transactions: m.transactions });
      if (m.type === "alerte") {
        setAlertesDirect((a) => [{ ...m.alerte, recue: Date.now() }, ...a].slice(0, 50));
        setNouvelles((n) => n + 1);
        if (m.alerte.niveau === "Élevé") {
          notifier(`Alerte ${m.alerte.id} – risque élevé : ${m.alerte.type} de ${montant(m.alerte.montant)}`, "danger",
                   `alertes/${m.alerte.id}`);
        }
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
  if (!utilisateur) return <Connexion surConnexion={setUtilisateur} />;

  const estAdmin = utilisateur.role === "Administrateur";
  const contexte = { utilisateur, estAdmin, notifier, alertesDirect, horloge, enDirect,
                     nouvelles, setNouvelles, setPartagesNonLus, conversation, setConversation };
  const [page, ...parametres] = route;

  let contenu;
  if (page === "tableau-de-bord") contenu = <TableauDeBord />;
  else if (page === "alertes" && parametres[0]) contenu = <Investigation id={+parametres[0]} />;
  else if (page === "alertes") contenu = <Alertes />;
  else if (page === "transactions") contenu = <Transactions idOuvert={parametres[0] ? +parametres[0] : null} />;
  else if (page === "graphe") contenu = <Graphe compte={parametres[0] || ""} />;
  else if (page === "temps") contenu = <AnalyseTemporelle />;
  else if (page === "assistant") contenu = <Assistant />;
  else if (page === "partages") contenu = <Partages />;
  else if (page === "admin" && estAdmin) contenu = <Administration />;
  else if (page === "admin") contenu = <div className="message erreur">Accès refusé : page réservée à l'administrateur.</div>;
  else contenu = <div className="vide">Page introuvable.</div>;

  return (
    <Contexte.Provider value={contexte}>
      <div className="application">
        <aside className="menu">
          <div className="logo">
            <span className="logo-icone"><Banque /></span>
            <div><strong>Centre d'investigation financière</strong><small>Détection des fraudes bancaires</small></div>
          </div>
          <nav>
            {MENU.filter((m) => !m.admin || estAdmin).map((m) => (
              <a key={m.route} href={`#/${m.route}`} className={page === m.route ? "actif" : ""}
                 onClick={() => m.route === "alertes" && setNouvelles(0)}>
                <span className="menu-icone">{m.icone}</span>{m.libelle}
                {m.route === "alertes" && nouvelles > 0 && <span className="pastille">{nouvelles > 99 ? "99+" : nouvelles}</span>}
                {m.route === "partages" && partagesNonLus > 0 && <span className="pastille">{partagesNonLus}</span>}
              </a>
            ))}
          </nav>
          <div className="menu-utilisateur">
            <div><strong>{utilisateur.nom_complet}</strong><small>{utilisateur.role}</small></div>
            <button onClick={() => { seDeconnecter(); setUtilisateur(null); location.hash = ""; }}>Déconnexion</button>
          </div>
        </aside>
        <div className="principal">
          <header className="barre-haut">
            <div className={`etat-direct ${enDirect ? "actif" : ""}`}>
              <span className="point" /> {enDirect ? "Temps réel connecté" : "Temps réel déconnecté"}
            </div>
            <div className="horloge">
              {horloge ? <>Heure simulée : <strong>{date(horloge.date_heure)}</strong> · {horloge.transactions.toLocaleString("fr-FR")} transactions analysées</>
                       : "Simulation à l'arrêt"}
            </div>
          </header>
          <main className="contenu">{contenu}</main>
        </div>
        <div className="toasts">
          {toasts.map((t) => (
            <div key={t.id} className={`toast ${t.type}`} onClick={() => t.lien && aller(t.lien)}>{t.texte}</div>
          ))}
        </div>
      </div>
    </Contexte.Provider>
  );
}
