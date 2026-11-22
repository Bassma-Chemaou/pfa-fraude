// Alertes.jsx – Liste des alertes avec filtres (cahier des charges §8.4, §8.5).
import { useEffect, useState } from "react";
import { api, date, montant, score, NIVEAUX, STATUTS } from "../api";
import { aller, useApp } from "../App";
import { Badge, Chargement, Erreur, Pagination, Panneau, useDonnees, Vide } from "../composants/Elements";

export default function Alertes() {
  const { nouvelles, setNouvelles } = useApp();
  const [filtres, setFiltres] = useState({ statut: "", niveau: "", compte: "", date_debut: "", date_fin: "" });
  const [page, setPage] = useState(1);
  const requete = new URLSearchParams({ page, taille: 25, ...Object.fromEntries(Object.entries(filtres).filter(([, v]) => v)) });
  const liste = useDonnees(() => api(`/api/alertes?${requete}`), [requete.toString()]);
  useEffect(() => { setNouvelles(0); }, [setNouvelles]);

  const changer = (cle) => (e) => { setFiltres({ ...filtres, [cle]: e.target.value }); setPage(1); };

  return (
    <div className="page">
      <div className="titre-page"><h1>Alertes</h1>
        {nouvelles > 0 && <button className="principal" onClick={() => { liste.recharger(); setNouvelles(0); }}>
          {nouvelles} nouvelle(s) alerte(s) – actualiser</button>}
      </div>
      <Panneau>
        <div className="filtres">
          <label>Niveau<select value={filtres.niveau} onChange={changer("niveau")}>
            <option value="">Tous</option>{NIVEAUX.slice(0, 2).map((n) => <option key={n}>{n}</option>)}</select></label>
          <label>Statut<select value={filtres.statut} onChange={changer("statut")}>
            <option value="">Tous</option>{STATUTS.map((s) => <option key={s}>{s}</option>)}</select></label>
          <label>Compte<input value={filtres.compte} onChange={changer("compte")} placeholder="ex. C1079679103" /></label>
          <label>Du<input type="date" value={filtres.date_debut} onChange={changer("date_debut")} /></label>
          <label>Au<input type="date" value={filtres.date_fin} onChange={changer("date_fin")} /></label>
        </div>
        <Erreur message={liste.erreur} />
        {liste.chargement && !liste.donnees ? <Chargement /> : liste.donnees?.alertes.length === 0 ? <Vide texte="Aucune alerte ne correspond aux filtres." /> : liste.donnees && (
          <>
            <table className="tableau cliquable">
              <thead><tr><th>Alerte</th><th>Niveau</th><th>Date</th><th>Type</th><th className="droite">Montant</th>
                <th>Comptes</th><th>Motif principal</th><th className="droite">Score</th><th>Statut</th></tr></thead>
              <tbody>
                {liste.donnees.alertes.map((a) => (
                  <tr key={a.id} onClick={() => aller(`alertes/${a.id}`)}>
                    <td><strong>#{a.id}</strong>{a.id_structure && <small className="etiquette">groupe</small>}</td>
                    <td><Badge valeur={a.niveau} /></td>
                    <td>{date(a.date_heure)}</td>
                    <td>{a.type || a.type_structure}</td>
                    <td className="droite">{montant(a.montant)}</td>
                    <td className="petit">{a.comptes.slice(0, 2).join(" → ")}{a.comptes.length > 2 && " …"}</td>
                    <td className="petit motif">{a.motifs[0]?.texte}</td>
                    <td className="droite">{score(a.score)}</td>
                    <td><Badge valeur={a.statut} type="statut" /></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pagination page={page} taille={25} total={liste.donnees.total} surChangement={setPage} />
          </>
        )}
      </Panneau>
    </div>
  );
}
