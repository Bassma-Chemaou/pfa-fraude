// AnalyseTemporelle.jsx – Une seule courbe dans le temps (§7.3), par heure ou par jour :
//   - tous les comptes : montant total échangé, avec les périodes qui contiennent des opérations suspectes ;
//   - un compte choisi : l'évolution de SON SOLDE, avec ses opérations suspectes.
import { useState } from "react";
import { api, date, montant, nb, TYPES } from "../api";
import { aller } from "../App";
import { Badge, Chargement, ComptesActifs, Erreur, Panneau, useDonnees } from "../composants/Elements";
import { CourbeTemporelle } from "../composants/Graphiques";

const etiquette = (periode, granularite) => {
  const [j, h] = periode.split("T");
  const [, m, d] = j.split("-");
  return granularite === "jour" ? `${d}/${m}` : `${d}/${m} ${h}h`;
};
const clePeriode = (iso, granularite) => (granularite === "jour" ? iso.slice(0, 10) : iso.slice(0, 13));

// Regroupe les opérations d'un compte par période : solde après la DERNIÈRE opération de la période
function soldesParPeriode(operations, granularite) {
  const periodes = new Map();
  for (const o of operations) {
    const cle = clePeriode(o.date_heure, granularite);
    const p = periodes.get(cle) || { periode: cle, operations: [], suspectes: 0 };
    p.operations.push(o);
    if (o.suspecte) p.suspectes += 1;
    p.solde = o.solde_apres;
    periodes.set(cle, p);
  }
  return [...periodes.values()];
}

// Une phrase qui aide à lire la courbe
function lecture(modeCompte, d, points) {
  if (!points.length) return null;
  if (modeCompte) {
    const vide = d.operations_du_compte.find((o) => o.solde_avant > 0 && o.solde_apres === 0);
    const susp = d.operations_du_compte.filter((o) => o.suspecte).length;
    return (
      <>
        {vide
          ? <>Le solde passe de <strong>{montant(vide.solde_avant)}</strong> à <strong>0 DH</strong> le {date(vide.date_heure)} ({vide.type}) :
              le compte a été <strong>vidé</strong>, c'est le schéma typique de fraude dans PaySim. </>
          : <>Le solde ne tombe jamais brutalement à 0 sur cette période. </>}
        {susp > 0 ? <>{nb(susp)} opération(s) de ce compte ont été jugées suspectes (points rouges).</> : <>Aucune opération de ce compte n'a été jugée suspecte.</>}
      </>
    );
  }
  const pic = points.reduce((a, b) => (b.valeur > a.valeur ? b : a));
  const totalSusp = points.reduce((t, p) => t + (p.suspectes || 0), 0);
  return (
    <>Le montant échangé le plus élevé est atteint le <strong>{pic.titre}</strong> ({montant(pic.valeur)}).
      Au total, <strong>{nb(totalSusp)}</strong> opération(s) suspecte(s) sur la période : plus le point rouge est gros,
      plus la période en contient.</>
  );
}

export default function AnalyseTemporelle({ compteInitial = "" }) {
  const [p, setP] = useState({ granularite: "heure", compte: compteInitial, type: "", date_debut: "", date_fin: "" });
  const [saisie, setSaisie] = useState(compteInitial);
  const modeCompte = Boolean(p.compte);
  const params = new URLSearchParams(Object.entries(p).filter(([, v]) => v));
  const analyse = useDonnees(() => api(`/api/analyse-temporelle?${params}`), [params.toString()]);
  const changer = (cle, valeur) => setP((x) => ({ ...x, [cle]: valeur }));
  const choisirCompte = (c) => { setSaisie(c); changer("compte", c); };
  const d = analyse.donnees;

  let points = [];
  if (d && modeCompte) {
    points = soldesParPeriode(d.operations_du_compte || [], p.granularite).map((x) => ({
      etiquette: etiquette(x.periode, p.granularite), titre: etiquette(x.periode, p.granularite),
      valeur: x.solde || 0, suspectes: x.suspectes,
      details: x.operations.map((o) => ({ texte: `${o.sens} ${o.type} ${montant(o.montant)}${o.suspecte ? " – suspecte" : ""}`, rouge: o.suspecte })),
    }));
  } else if (d) {
    points = d.serie.map((x) => ({
      etiquette: etiquette(x.periode, p.granularite), titre: etiquette(x.periode, p.granularite),
      valeur: x.montant_total || 0, suspectes: x.suspectes,
      details: [`${nb(x.transactions)} transactions`,
                ...(x.suspectes ? [{ texte: `${nb(x.suspectes)} suspecte(s) · ${montant(x.montant_suspect)}`, rouge: true }] : [])],
    }));
  }

  return (
    <div className="page">
      <div className="titre-page"><h1>Analyse temporelle</h1></div>
      <Panneau>
        <div className="filtres">
          <label>Comptes
            <div className="segment">
              <button className={!modeCompte ? "actif" : ""} onClick={() => { setSaisie(""); changer("compte", ""); }}>Tous les comptes</button>
              <button className={modeCompte ? "actif" : ""} onClick={() => !modeCompte && d?.comptes_actifs?.[0] && choisirCompte(d.comptes_actifs[0].compte)}>Un compte</button>
            </div>
          </label>
          <label>Compte
            <form onSubmit={(e) => { e.preventDefault(); changer("compte", saisie.trim()); }} style={{ display: "flex", gap: 6 }}>
              <input value={saisie} onChange={(e) => setSaisie(e.target.value)} />
              <button>Afficher</button>
            </form>
          </label>
          <label>Type d'opération
            <select value={p.type} onChange={(e) => changer("type", e.target.value)}>
              <option value="">Tous les types</option>{TYPES.map((t) => <option key={t}>{t}</option>)}
            </select>
          </label>
          <label>Du<input type="date" value={p.date_debut} onChange={(e) => changer("date_debut", e.target.value)} /></label>
          <label>Au<input type="date" value={p.date_fin.slice(0, 10)} onChange={(e) => changer("date_fin", e.target.value ? `${e.target.value}T23:59` : "")} /></label>
          <label>Regrouper
            <div className="segment">
              <button className={p.granularite === "heure" ? "actif" : ""} onClick={() => changer("granularite", "heure")}>Par heure</button>
              <button className={p.granularite === "jour" ? "actif" : ""} onClick={() => changer("granularite", "jour")}>Par jour</button>
            </div>
          </label>
        </div>
        <ComptesActifs comptes={d?.comptes_actifs} actif={p.compte} surChoix={choisirCompte}
                       texte="Comptes les plus actifs (un clic pour voir l'évolution de leur solde) :" />
        {d?.periode_disponible?.debut && (
          <p className="aide">Données analysées disponibles du {date(d.periode_disponible.debut)} au {date(d.periode_disponible.fin)} (période simulée).</p>
        )}
      </Panneau>

      <Erreur message={analyse.erreur} />
      {!d ? !analyse.erreur && <Chargement /> : (
        <>
          <Panneau titre={modeCompte ? `Évolution du solde du compte ${p.compte}` : "Montant total échangé dans le temps"}
                   sousTitre={`${p.granularite === "jour" ? "Par jour" : "Par heure"}${p.type ? ` · ${p.type}` : " · tous les types"} · points rouges = opérations suspectes`}
                   actions={modeCompte && <a onClick={() => aller(`graphe/${p.compte}`)}>Voir son réseau →</a>}>
            <CourbeTemporelle points={points} escalier={modeCompte} hauteur={300}
                              titreX={`Temps (${p.granularite === "jour" ? "jour/mois" : "jour/mois heure"})`}
                              titreY={modeCompte ? "Solde du compte (DH)" : "Montant échangé (DH)"}
                              nomValeur={modeCompte ? "Solde après opération" : "Montant total échangé"}
                              couleur={modeCompte ? "#6D4AFF" : "#2E5BFF"} />
            {points.length > 0 && <div className="note" style={{ marginTop: 12 }}><strong>Lecture : </strong>{lecture(modeCompte, d, points)}</div>}
            {modeCompte && points.length === 1 && (
              <p className="aide">Ce compte n'a qu'une seule période d'activité : dans PaySim, la plupart des comptes ne font qu'une
                opération. Choisissez un compte actif dans la liste ci-dessus pour une courbe plus parlante.</p>
            )}
          </Panneau>
          {modeCompte && d.operations_du_compte?.length > 0 && (
            <Panneau titre={`Opérations du compte (${nb(d.operations_du_compte.length)})`} sousTitre="Dans l'ordre chronologique · cliquer pour le détail">
              <div style={{ maxHeight: 420, overflowY: "auto" }}>
              <table className="tableau cliquable">
                <thead><tr><th>Date</th><th>Sens</th><th>Type</th><th className="droite">Montant</th><th className="droite">Solde avant</th><th className="droite">Solde après</th><th>Modèle</th></tr></thead>
                <tbody>{d.operations_du_compte.map((o) => (
                  <tr key={o.id} className={o.suspecte ? "ligne-alerte" : ""} onClick={() => aller(`transactions/${o.id}`)}>
                    <td>{date(o.date_heure)}</td><td>{o.sens}</td><td><span className="chrono-type">{o.type}</span></td>
                    <td className="droite">{montant(o.montant)}</td><td className="droite">{montant(o.solde_avant)}</td>
                    <td className="droite">{montant(o.solde_apres)}</td><td>{o.niveau ? <Badge valeur={o.niveau} /> : "—"}</td></tr>
                ))}</tbody>
              </table>
              </div>
            </Panneau>
          )}
        </>
      )}
    </div>
  );
}
