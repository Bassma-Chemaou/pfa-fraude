// Connexion.jsx – Page de connexion (cahier des charges §13.1 : authentification).
import { useState } from "react";
import { seConnecter } from "../api";
import { Banque } from "../composants/Icones";

export default function Connexion({ surConnexion }) {
  const [nom, setNom] = useState("");
  const [motDePasse, setMotDePasse] = useState("");
  const [erreur, setErreur] = useState(null);
  const [envoi, setEnvoi] = useState(false);

  const valider = async (e) => {
    e.preventDefault();
    setEnvoi(true); setErreur(null);
    try { surConnexion(await seConnecter(nom, motDePasse)); }
    catch (err) { setErreur(err.message); }
    finally { setEnvoi(false); }
  };

  return (
    <div className="page-connexion">
      <form className="carte-connexion" onSubmit={valider}>
        <div className="logo grand"><span className="logo-icone"><Banque /></span>
          <div><strong>Centre d'investigation financière</strong><small>Détection des fraudes bancaires</small></div>
        </div>
        <label>Nom d'utilisateur<input value={nom} onChange={(e) => setNom(e.target.value)} autoFocus required /></label>
        <label>Mot de passe<input type="password" value={motDePasse} onChange={(e) => setMotDePasse(e.target.value)} required /></label>
        {erreur && <div className="message erreur">{erreur}</div>}
        <button className="principal" disabled={envoi}>{envoi ? "Connexion…" : "Se connecter"}</button>
        <p className="aide">Plateforme réservée aux employés de la banque. Données de démonstration simulées (PaySim).</p>
      </form>
    </div>
  );
}
