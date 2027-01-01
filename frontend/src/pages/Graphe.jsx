// Graphe.jsx – Exploration du graphe transactionnel (cahier des charges §6.5).
import { useCallback, useState } from "react";
import { api, date, montant, nb } from "../api";
import { aller } from "../App";
import { Badge, Chargement, ComptesActifs, Erreur, Panneau, useDonnees, Vide } from "../composants/Elements";
import GrapheReseau from "../composants/GrapheReseau";
import { Lecture } from "../composants/Graphiques";

export default function Graphe({ compte }) {
  const [saisie, setSaisie] = useState(compte);
  // Réseau des partenaires directs du compte (qui lui envoie, à qui il envoie) : lisible d'un coup d'œil
  const graphe = useDonnees(() => (compte ? api(`/api/graphe/${compte}`) : Promise.resolve(null)), [compte]);
  const profil = useDonnees(() => (compte ? api(`/api/comptes/${compte}`) : Promise.resolve(null)), [compte]);
  const actifs = useDonnees(() => api("/api/comptes-actifs"), []);
  const surClicCompte = useCallback((c) => { setSaisie(c); aller(`graphe/${c}`); }, []);
  const surClicTransaction = useCallback((id) => aller(`transactions/${id}`), []);

  return (
    <div className="page">
      <div className="titre-page"><h1>Graphe transactionnel</h1></div>
      <Panneau>
        <form className="filtres" onSubmit={(e) => { e.preventDefault(); aller(`graphe/${saisie.trim()}`); }}>
          <label>Compte<input value={saisie} onChange={(e) => setSaisie(e.target.value)} /></label>
          <button className="principal">Afficher</button>
        </form>
        <ComptesActifs comptes={actifs.donnees} actif={compte} surChoix={(c) => { setSaisie(c); aller(`graphe/${c}`); }}
                       texte="Comptes les plus actifs (un clic pour voir leur réseau) :" />
      </Panneau>
      {!compte ? <Vide texte="Saisir un identifiant de compte (ou cliquer sur un compte depuis une alerte)." /> : (
        <div className="grille-graphe">
          <Panneau titre={`Réseau autour de ${compte}`}>
            <Erreur message={graphe.erreur} />
            {graphe.donnees ? <GrapheReseau graphe={graphe.donnees} hauteur={520} surClicCompte={surClicCompte}
                                            surClicTransaction={surClicTransaction} /> : !graphe.erreur && <Chargement />}
            <Lecture>chaque rond est un compte et chaque flèche un envoi d'argent, du compte qui paie vers celui qui reçoit
              (le montant est écrit sur la flèche). Le compte étudié a un contour épais. Rouge = risque élevé, orange = modéré,
              vert = faible. Cliquez sur un rond pour vous déplacer, sur une flèche pour voir l'opération.</Lecture>
          </Panneau>
          <Panneau titre="Résumé du compte">
            {profil.donnees ? <ProfilCompte p={profil.donnees} /> : !profil.erreur && <Chargement />}
          </Panneau>
        </div>
      )}
    </div>
  );
}

// Résumé du compte : l'essentiel en une phrase et trois chiffres, puis ses alertes et ses dernières opérations.
function ProfilCompte({ p }) {
  const id = p.compte.id_compte;
  const niveaux = p.alertes.map((a) => a.niveau);
  const risque = niveaux.includes("Élevé") ? "Élevé" : niveaux.includes("Modéré") ? "Modéré" : null;
  const partenaires = p.envois.partenaires + p.receptions.partenaires;
  const phrase = (n, verbe) => (n === 0 ? `n'a ${verbe} aucune opération` : `a ${verbe} ${nb(n)} opération${n > 1 ? "s" : ""}`);
  return (
    <div className="resume-compte">
      <div className="resume-entete">
        <span className="num">{id}</span>
        {risque ? <Badge valeur={risque} /> : <span className="badge vert">Aucune alerte</span>}
      </div>
      <p className="resume-phrase">
        Ce compte {phrase(p.envois.nombre, "envoyé")}{p.envois.nombre ? ` (${montant(p.envois.montant_total)})` : ""} et{" "}
        {phrase(p.receptions.nombre, "reçu")}{p.receptions.nombre ? ` (${montant(p.receptions.montant_total)})` : ""},
        avec {nb(partenaires)} autre{partenaires > 1 ? "s" : ""} compte{partenaires > 1 ? "s" : ""}.
      </p>
      <div className="chiffres-compte">
        <div><span>Envoyé</span><strong>{montant(p.envois.montant_total)}</strong></div>
        <div><span>Reçu</span><strong>{montant(p.receptions.montant_total)}</strong></div>
        <div><span>Alertes</span><strong>{nb(p.alertes.length)}</strong></div>
      </div>
      {p.alertes.length > 0 && <>
        <h4>Alertes sur ce compte</h4>
        <ul className="lignes-compte">{p.alertes.slice(0, 4).map((a) => (
          <li key={a.id} onClick={() => aller(`alertes/${a.id}`)}>
            <span>Alerte #{a.id}</span><Badge valeur={a.niveau} /><span className="petit">{a.statut}</span>
          </li>))}</ul>
      </>}
      <h4>Dernières opérations</h4>
      <ul className="lignes-compte">{p.dernieres_transactions.slice(0, 5).map((t) => (
        <li key={t.id} onClick={() => aller(`transactions/${t.id}`)}>
          <span className="petit">{date(t.date_heure)}</span>
          <span>{t.compte_emetteur === id ? "Envoi" : "Réception"} · {t.type}</span>
          <strong className="num">{montant(t.montant)}</strong>
        </li>))}</ul>
      <button style={{ marginTop: 12, width: "100%" }} onClick={() => aller(`temps/${id}`)}>Voir l'évolution de son solde →</button>
    </div>
  );
}
