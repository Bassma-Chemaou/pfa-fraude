// Transactions.jsx – Recherche, filtres, tri et détail des transactions (cahier des charges §5.2).
import { useState } from "react";
import { api, date, montant, score, NIVEAUX, TYPES } from "../api";
import { aller, useApp } from "../App";
import { Badge, Chargement, Erreur, Fenetre, Pagination, Panneau, useDonnees, Vide } from "../composants/Elements";
import { BarresPourcentage, Lecture } from "../composants/Graphiques";

const FILTRES_VIDES = { compte: "", type: "", niveau: "", suspectes: false, montant_min: "", montant_max: "",
                        date_debut: "", date_fin: "", tri: "date", ordre: "desc" };

export default function Transactions({ idOuvert }) {
  const [filtres, setFiltres] = useState(FILTRES_VIDES);
  const [page, setPage] = useState(1);
  const params = new URLSearchParams({ page, taille: 25 });
  Object.entries(filtres).forEach(([k, v]) => { if (v !== "" && v !== false) params.set(k, v); });
  const liste = useDonnees(() => api(`/api/transactions?${params}`), [params.toString()]);
  const changer = (cle) => (e) => { setFiltres({ ...filtres, [cle]: e.target.type === "checkbox" ? e.target.checked : e.target.value }); setPage(1); };
  const trier = (colonne) => setFiltres({ ...filtres, tri: colonne, ordre: filtres.tri === colonne && filtres.ordre === "desc" ? "asc" : "desc" });
  const fleche = (c) => (filtres.tri === c ? (filtres.ordre === "desc" ? " ▼" : " ▲") : "");

  return (
    <div className="page">
      <div className="titre-page"><h1>Transactions</h1></div>
      <Panneau>
        <div className="filtres">
          <label>Compte<input value={filtres.compte} onChange={changer("compte")} placeholder="émetteur ou destinataire" /></label>
          <label>Type<select value={filtres.type} onChange={changer("type")}><option value="">Tous</option>
            {TYPES.map((t) => <option key={t}>{t}</option>)}</select></label>
          <label>Niveau<select value={filtres.niveau} onChange={changer("niveau")}><option value="">Tous</option>
            {NIVEAUX.map((n) => <option key={n}>{n}</option>)}</select></label>
          <label>Montant min<input type="number" value={filtres.montant_min} onChange={changer("montant_min")} /></label>
          <label>Montant max<input type="number" value={filtres.montant_max} onChange={changer("montant_max")} /></label>
          <label>Du<input type="date" value={filtres.date_debut} onChange={changer("date_debut")} /></label>
          <label>Au<input type="date" value={filtres.date_fin} onChange={changer("date_fin")} /></label>
          <label className="case"><input type="checkbox" checked={filtres.suspectes} onChange={changer("suspectes")} /> Suspectes uniquement</label>
          <button onClick={() => { setFiltres(FILTRES_VIDES); setPage(1); }}>Réinitialiser</button>
        </div>
        <Erreur message={liste.erreur} />
        {liste.chargement && !liste.donnees ? <Chargement /> : liste.donnees?.transactions.length === 0 ? <Vide texte="Aucune transaction." /> : liste.donnees && (
          <>
            <table className="tableau cliquable">
              <thead><tr><th>ID</th><th className="triable" onClick={() => trier("date")}>Date{fleche("date")}</th>
                <th className="triable" onClick={() => trier("type")}>Type{fleche("type")}</th><th>Émetteur</th><th>Destinataire</th>
                <th className="droite triable" onClick={() => trier("montant")}>Montant{fleche("montant")}</th>
                <th className="droite triable" onClick={() => trier("score")}>Score{fleche("score")}</th><th>Niveau</th></tr></thead>
              <tbody>
                {liste.donnees.transactions.map((t) => (
                  <tr key={t.id} onClick={() => aller(`transactions/${t.id}`)}>
                    <td>{t.id}</td><td>{date(t.date_heure)}</td><td>{t.type}</td>
                    <td className="petit">{t.compte_emetteur}</td><td className="petit">{t.compte_destinataire}</td>
                    <td className="droite">{montant(t.montant)}</td><td className="droite">{score(t.score)}</td>
                    <td><Badge valeur={t.niveau} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
            <Pagination page={page} taille={25} total={liste.donnees.total} surChangement={setPage} />
          </>
        )}
      </Panneau>
      {idOuvert && <DetailTransaction id={idOuvert} surFermeture={() => aller("transactions")} />}
    </div>
  );
}

export function DetailTransaction({ id, surFermeture }) {
  const { enqueteur } = useApp();   // le graphe n'est ouvert qu'aux analystes
  const d = useDonnees(() => api(`/api/transactions/${id}`), [id]);
  const t = d.donnees;
  return (
    <Fenetre titre={`Transaction ${id}`} surFermeture={surFermeture} large>
      <Erreur message={d.erreur} />
      {!t ? !d.erreur && <Chargement /> : (
        <div className="grille-2">
          <div>
            <dl className="details">
              <dt>Date et heure</dt><dd>{date(t.date_heure)}</dd>
              <dt>Type</dt><dd>{t.type}</dd>
              <dt>Émetteur</dt><dd>{enqueteur ? <a href={`#/graphe/${t.compte_emetteur}`}>{t.compte_emetteur}</a> : t.compte_emetteur}</dd>
              <dt>Destinataire</dt><dd>{enqueteur ? <a href={`#/graphe/${t.compte_destinataire}`}>{t.compte_destinataire}</a> : t.compte_destinataire}</dd>
              <dt>Montant</dt><dd className="montant-fort">{montant(t.montant)}</dd>
              <dt>Solde émetteur</dt><dd>{montant(t.solde_avant_emetteur)} → {montant(t.solde_apres_emetteur)}</dd>
              <dt>Solde destinataire</dt><dd>{montant(t.solde_avant_dest)} → {montant(t.solde_apres_dest)}</dd>
              <dt>Résultat du modèle</dt><dd><Badge valeur={t.niveau} /> {score(t.score)} · {t.version_modele}</dd>
              <dt>Alertes</dt><dd>{t.alertes.length ? t.alertes.map((a) => <a key={a.id} href={`#/alertes/${a.id}`}>Alerte #{a.id} ({a.statut}) </a>) : "aucune"}</dd>
            </dl>
            {t.motifs.length > 0 && <><h4>Motifs de signalement</h4><BarresPourcentage elements={t.motifs} />
              <Lecture>chaque ligne est une raison du signalement ; la barre donne son poids dans la décision du modèle.</Lecture></>}
            {t.structures.length > 0 && <><h4>Structures du graphe</h4>
              <ul>{t.structures.map((s) => <li key={s.id}>{s.type} : {s.description}</li>)}</ul></>}
          </div>
          <div>
            <h4>Chronologie des deux comptes (±24 h)</h4>
            <ul className="chrono">
              {t.chronologie.map((x) => (
                <li key={x.id} className={x.id === t.id ? "courant" : ""}>
                  <span>{date(x.date_heure)}</span><span className="chrono-type">{x.type}</span>
                  <span className="petit">{x.compte_emetteur} → {x.compte_destinataire}</span><strong>{montant(x.montant)}</strong>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </Fenetre>
  );
}
