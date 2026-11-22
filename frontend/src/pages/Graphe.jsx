// Graphe.jsx – Exploration du graphe transactionnel (cahier des charges §6.5).
import { useCallback, useState } from "react";
import { api, date, montant, nb } from "../api";
import { aller } from "../App";
import { Badge, Chargement, Erreur, Panneau, useDonnees, Vide } from "../composants/Elements";
import GrapheReseau from "../composants/GrapheReseau";

export default function Graphe({ compte }) {
  const [saisie, setSaisie] = useState(compte);
  const [profondeur, setProfondeur] = useState(1);
  const graphe = useDonnees(() => (compte ? api(`/api/graphe/${compte}?profondeur=${profondeur}`) : Promise.resolve(null)),
                            [compte, profondeur]);
  const profil = useDonnees(() => (compte ? api(`/api/comptes/${compte}`) : Promise.resolve(null)), [compte]);
  const surClicCompte = useCallback((c) => { setSaisie(c); aller(`graphe/${c}`); }, []);
  const surClicTransaction = useCallback((id) => aller(`transactions/${id}`), []);

  return (
    <div className="page">
      <div className="titre-page"><h1>Graphe transactionnel</h1></div>
      <Panneau>
        <form className="filtres" onSubmit={(e) => { e.preventDefault(); aller(`graphe/${saisie.trim()}`); }}>
          <label>Compte<input value={saisie} onChange={(e) => setSaisie(e.target.value)} placeholder="ex. C1079679103" /></label>
          <label>Profondeur<select value={profondeur} onChange={(e) => setProfondeur(+e.target.value)}>
            <option value={1}>1 – partenaires directs</option><option value={2}>2 – partenaires des partenaires</option></select></label>
          <button className="principal">Afficher</button>
        </form>
      </Panneau>
      {!compte ? <Vide texte="Saisir un identifiant de compte (ou cliquer sur un compte depuis une alerte)." /> : (
        <div className="grille-graphe">
          <Panneau titre={`Réseau autour de ${compte}`}>
            <Erreur message={graphe.erreur} />
            {graphe.donnees ? <GrapheReseau graphe={graphe.donnees} hauteur={560} surClicCompte={surClicCompte}
                                            surClicTransaction={surClicTransaction} /> : !graphe.erreur && <Chargement />}
          </Panneau>
          <Panneau titre="Compte sélectionné">
            {profil.donnees ? <ProfilCompte p={profil.donnees} /> : !profil.erreur && <Chargement />}
          </Panneau>
        </div>
      )}
    </div>
  );
}

function ProfilCompte({ p }) {
  return (
    <div>
      <h4>{p.compte.id_compte}</h4>
      <div className="profil">
        <div><span>Envois</span><strong>{nb(p.envois.nombre)}</strong></div>
        <div><span>Montant envoyé</span><strong>{montant(p.envois.montant_total)}</strong></div>
        <div><span>Réceptions</span><strong>{nb(p.receptions.nombre)}</strong></div>
        <div><span>Montant reçu</span><strong>{montant(p.receptions.montant_total)}</strong></div>
        <div><span>Partenaires</span><strong>{nb(p.envois.partenaires + p.receptions.partenaires)}</strong></div>
        <div><span>Alertes</span><strong>{nb(p.alertes.length)}</strong></div>
      </div>
      {p.alertes.length > 0 && <><h4>Alertes liées</h4>
        <ul className="liste-simple">{p.alertes.slice(0, 8).map((a) => (
          <li key={a.id}><a href={`#/alertes/${a.id}`}>Alerte #{a.id}</a> <Badge valeur={a.niveau} /> <Badge valeur={a.statut} type="statut" /></li>
        ))}</ul></>}
      <h4>Dernières transactions</h4>
      <ul className="chrono">{p.dernieres_transactions.slice(0, 10).map((t) => (
        <li key={t.id} onClick={() => aller(`transactions/${t.id}`)}>
          <span>{date(t.date_heure)}</span><span className="chrono-type">{t.type}</span><strong>{montant(t.montant)}</strong>
          {t.niveau && t.niveau !== "Faible" && <Badge valeur={t.niveau} />}
        </li>))}</ul>
    </div>
  );
}
