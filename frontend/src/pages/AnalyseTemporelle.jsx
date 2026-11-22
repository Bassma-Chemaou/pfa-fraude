// AnalyseTemporelle.jsx – Évolution dans le temps, heure de la journée, comparaison de périodes (§7.3).
import { useState } from "react";
import { api, nb, montant } from "../api";
import { Chargement, Erreur, Panneau, useDonnees } from "../composants/Elements";
import { Barres, Courbes } from "../composants/Graphiques";

export default function AnalyseTemporelle() {
  const [p, setP] = useState({ granularite: "heure", compte: "", date_debut: "", date_fin: "" });
  const params = new URLSearchParams(Object.entries(p).filter(([, v]) => v));
  const analyse = useDonnees(() => api(`/api/analyse-temporelle?${params}`), [params.toString()]);
  const changer = (cle) => (e) => setP({ ...p, [cle]: e.target.value });
  const d = analyse.donnees;
  const etiquette = (periode) => (p.granularite === "jour" ? periode.slice(5) : periode.slice(5).replace("T", " ") + "h");

  return (
    <div className="page">
      <div className="titre-page"><h1>Analyse temporelle</h1></div>
      <Panneau>
        <div className="filtres">
          <label>Granularité<select value={p.granularite} onChange={changer("granularite")}>
            <option value="heure">Par heure</option><option value="jour">Par jour</option></select></label>
          <label>Compte (facultatif)<input value={p.compte} onChange={changer("compte")} placeholder="ex. C1079679103" /></label>
          <label>Du<input type="date" value={p.date_debut} onChange={changer("date_debut")} /></label>
          <label>Au<input type="date" value={p.date_fin} onChange={changer("date_fin")} /></label>
        </div>
      </Panneau>
      <Erreur message={analyse.erreur} />
      {!d ? !analyse.erreur && <Chargement /> : (
        <>
          <div className="grille-2">
            <Panneau titre="Évolution des transactions et des transactions suspectes">
              <Courbes etiquettes={d.serie.map((x) => etiquette(x.periode))} series={[
                { nom: "Transactions", couleur: "#2f5bea", valeurs: d.serie.map((x) => x.transactions) },
                { nom: "Suspectes", couleur: "#dc2626", valeurs: d.serie.map((x) => x.suspectes), axe: "droite" }]} />
            </Panneau>
            <Panneau titre="Taux de transactions suspectes selon l'heure de la journée (%)">
              <Barres donnees={d.par_heure_de_la_journee.map((h) => ({ label: `${h.heure}h`, valeur: h.taux_suspectes_pct,
                couleur: h.heure <= 7 ? "#7c3aed" : "#2f5bea" }))} format={(v) => `${v.toFixed(2)} %`} />
              <p className="aide">En violet : la nuit (0h–7h), où l'activité normale est faible.</p>
            </Panneau>
          </div>
          <Panneau titre="Montants échangés">
            <Courbes etiquettes={d.serie.map((x) => etiquette(x.periode))} series={[
              { nom: "Montant total (DH)", couleur: "#0f766e", valeurs: d.serie.map((x) => x.montant_total || 0) },
              { nom: "Score moyen", couleur: "#ea580c", valeurs: d.serie.map((x) => x.score_moyen || 0), axe: "droite" }]} />
          </Panneau>
          <ComparaisonPeriodes compte={p.compte} debut={d.serie[0]?.periode} fin={d.serie.at(-1)?.periode} />
        </>
      )}
    </div>
  );
}

function ComparaisonPeriodes({ compte, debut: premiere, fin: derniere }) {
  const [a, setA] = useState({ debut: "", fin: "" });
  const [b, setB] = useState({ debut: "", fin: "" });
  const [resultat, setResultat] = useState(null);
  const [erreur, setErreur] = useState(null);
  const resumer = async ({ debut, fin }) => {
    const q = new URLSearchParams({ granularite: "jour", date_debut: debut, date_fin: `${fin}T23:59`, ...(compte && { compte }) });
    const serie = (await api(`/api/analyse-temporelle?${q}`)).serie;
    const s = (cle) => serie.reduce((t, x) => t + (x[cle] || 0), 0);
    return { transactions: s("transactions"), suspectes: s("suspectes"), montant: s("montant_total") };
  };
  const comparer = async () => {
    setErreur(null);
    try { setResultat(await Promise.all([resumer(a), resumer(b)])); } catch (e) { setErreur(e.message); }
  };
  const ligne = (titre, cle, f) => (
    <tr><td>{titre}</td><td className="droite">{f(resultat[0][cle])}</td><td className="droite">{f(resultat[1][cle])}</td>
      <td className="droite">{resultat[0][cle] && resultat[1][cle] ? `${((resultat[1][cle] / resultat[0][cle] - 1) * 100).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} %` : "—"}</td></tr>
  );
  return (
    <Panneau titre="Comparer deux périodes">
      <div className="filtres">
        <label>Période A – du<input type="date" value={a.debut} onChange={(e) => setA({ ...a, debut: e.target.value })} /></label>
        <label>au<input type="date" value={a.fin} onChange={(e) => setA({ ...a, fin: e.target.value })} /></label>
        <label>Période B – du<input type="date" value={b.debut} onChange={(e) => setB({ ...b, debut: e.target.value })} /></label>
        <label>au<input type="date" value={b.fin} onChange={(e) => setB({ ...b, fin: e.target.value })} /></label>
        <button className="principal" disabled={!a.debut || !a.fin || !b.debut || !b.fin} onClick={comparer}>Comparer</button>
      </div>
      {premiere && <p className="aide">Données analysées disponibles du {premiere.slice(0, 10)} au {derniere.slice(0, 10)}
        (période simulée). Choisir deux périodes dans cet intervalle, par exemple deux jours.</p>}
      <Erreur message={erreur} />
      {resultat && (resultat[0].transactions === 0 || resultat[1].transactions === 0) &&
        <p className="aide">Une des périodes ne contient aucune transaction analysée : la comparaison n'a pas de sens.</p>}
      {resultat && (
        <table className="tableau"><thead><tr><th /><th className="droite">Période A</th><th className="droite">Période B</th><th className="droite">Évolution</th></tr></thead>
          <tbody>{ligne("Transactions", "transactions", nb)}{ligne("Transactions suspectes", "suspectes", nb)}{ligne("Montant total", "montant", montant)}</tbody>
        </table>
      )}
    </Panneau>
  );
}
