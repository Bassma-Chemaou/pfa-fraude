// Connexion.jsx – Page de connexion (cahier des charges §13.1 : authentification).
// Un seul formulaire pour tous : le rôle (analyste, expert, administrateur, client) vient du compte,
// il n'est jamais affiché ni choisi sur cette page.
import { useState } from "react";
import { seConnecter } from "../api";
import { Banque, Cadenas } from "../composants/Icones";

// Comptes (x, y, rayon) et transactions (liens) du petit réseau décoratif
const NOEUDS = [[60, 120, 5], [200, 80, 7], [340, 160, 6], [450, 90, 4], [240, 250, 9], [110, 330, 5], [260, 430, 5]];
const LIENS = ["M60 120 L200 80", "M200 80 L340 160", "M340 160 L450 90", "M200 80 L240 250", "M240 250 L400 320",
               "M340 160 L240 250", "M340 160 L400 320", "M240 250 L110 330", "M110 330 L60 120", "M110 330 L260 430",
               "M260 430 L400 320"];

export default function Connexion({ surConnexion }) {
  const [nom, setNom] = useState("");
  const [motDePasse, setMotDePasse] = useState("");
  const [erreur, setErreur] = useState(null);
  const [envoi, setEnvoi] = useState(false);

  const valider = async (e) => {
    e.preventDefault();
    setEnvoi(true); setErreur(null);
    try { surConnexion(await seConnecter(nom.trim(), motDePasse)); }
    catch (err) { setErreur(err.message); }
    finally { setEnvoi(false); }
  };

  return (
    <div className="page-connexion">
      <section className="connexion-visuel">
        <div className="logo"><span className="logo-icone"><Banque /></span>
          <div><strong>FraudGuard</strong><small>Centre d'investigation financière</small></div>
        </div>
        {/* Réseau animé : il flotte doucement, l'argent circule sur les liens, le compte suspect (rouge) pulse */}
        <svg className="connexion-reseau" viewBox="0 0 500 500" fill="none" aria-hidden="true">
          <g className="reseau-liens" stroke="#E8D49A" strokeOpacity=".35">
            {LIENS.map((d, k) => <path key={k} id={`lien${k}`} d={d} />)}
          </g>
          {LIENS.map((_, k) => (
            <circle key={k} r="2.6" fill={k === 4 || k === 6 ? "#FF8A93" : "#E8D49A"}>
              <animateMotion dur={`${5 + (k % 4) * 1.5}s`} begin={`-${k * 0.7}s`} repeatCount="indefinite">
                <mpath href={`#lien${k}`} />
              </animateMotion>
            </circle>
          ))}
          <g fill="#E8D49A">
            {NOEUDS.map(([x, y, r], k) => (
              <circle key={k} className="reseau-noeud" cx={x} cy={y} r={r} style={{ animationDelay: `${-k * 0.9}s` }} />
            ))}
          </g>
          <circle cx="400" cy="320" r="9" fill="#D92D3A" />
          <circle className="reseau-alerte" cx="400" cy="320" r="10" stroke="#D92D3A" strokeWidth="2" />
          <circle className="reseau-alerte retard" cx="400" cy="320" r="10" stroke="#D92D3A" strokeWidth="2" />
        </svg>
        <h2>Détecter la fraude <em>avant</em> qu'elle ne coûte.</h2>
        <p>Intelligence artificielle, analyse temporelle et graphe des transactions : chaque opération suspecte
          est expliquée, vérifiée par le client et traitée en temps réel par l'analyste.</p>
        <div className="connexion-chiffres">
          <div><strong>99,5 %</strong><span>des fraudes détectées (test)</span></div>
          <div><strong>0,83</strong><span>PR-AUC du modèle final</span></div>
          <div><strong>13</strong><span>variables expliquées (SHAP)</span></div>
        </div>
      </section>
      <section className="connexion-formulaire">
        <form className="carte-connexion" onSubmit={valider}>
          <h1>Connexion</h1>
          <p className="doux">Accédez à votre espace sécurisé.</p>
          <label>Identifiant
            <input value={nom} onChange={(e) => setNom(e.target.value)} autoFocus required autoComplete="username" />
          </label>
          <label>Mot de passe<input type="password" value={motDePasse} onChange={(e) => setMotDePasse(e.target.value)} required autoComplete="current-password" /></label>
          {erreur && <div className="message erreur">{erreur}</div>}
          <button className="principal" disabled={envoi}>{envoi ? "Connexion…" : "Se connecter →"}</button>
          <div className="securite"><Cadenas taille={14} /> Connexion sécurisée · mots de passe chiffrés</div>
        </form>
        <footer className="credits">
          <span>Réalisé par</span>
          <strong>Bassma Chemaou El Fihri</strong> et <strong>Yassine Chaymae</strong>
        </footer>
      </section>
    </div>
  );
}
