// Partages.jsx – Alertes partagées entre employés, avec accusé de réception.
import { useEffect } from "react";
import { api, date } from "../api";
import { aller, useApp } from "../App";
import { Badge, Chargement, Erreur, Panneau, useDonnees, Vide } from "../composants/Elements";

export default function Partages() {
  const { notifier, setPartagesNonLus } = useApp();
  const p = useDonnees(() => api("/api/partages"), []);
  useEffect(() => {
    if (p.donnees) setPartagesNonLus(p.donnees.recus.filter((x) => x.statut === "Envoyé").length);
  }, [p.donnees, setPartagesNonLus]);

  const accuser = async (partage, statut) => {
    try { await api(`/api/partages/${partage.id}/accuse`, { methode: "POST", corps: { statut } }); p.recharger(); }
    catch (e) { notifier(e.message, "danger"); }
  };
  const ouvrir = async (partage) => {
    if (partage.statut === "Envoyé") await accuser(partage, "Reçu");
    aller(`alertes/${partage.id_alerte}`);
  };

  if (p.chargement && !p.donnees) return <Chargement />;
  if (p.erreur) return <Erreur message={p.erreur} />;
  return (
    <div className="page">
      <div className="titre-page"><h1>Partages</h1></div>
      <div className="colonne">
        <Panneau titre="Reçus">
          {p.donnees.recus.length === 0 ? <Vide texte="Aucune alerte partagée avec vous." /> : (
            <table className="tableau"><thead><tr><th>Date</th><th>De</th><th>Alerte</th><th>Type de fraude</th><th>Message</th><th>Statut</th><th /></tr></thead>
              <tbody>{p.donnees.recus.map((x) => (
                <tr key={x.id}>
                  <td>{date(x.date)}</td><td>{x.expediteur}</td>
                  <td><a href="#" onClick={(e) => { e.preventDefault(); ouvrir(x); }}>#{x.id_alerte}</a> <Badge valeur={x.niveau} /></td>
                  <td>{x.type_fraude}</td><td className="petit">{x.message}</td><td><Badge valeur={x.statut} type="statut" /></td>
                  <td>{x.statut !== "Pris en charge" && <button className="principal petit-bouton" onClick={() => accuser(x, "Pris en charge")}>Prendre en charge</button>}</td>
                </tr>))}</tbody></table>
          )}
        </Panneau>
        <Panneau titre="Envoyés (accusés de réception)">
          {p.donnees.envoyes.length === 0 ? <Vide texte="Vous n'avez partagé aucune alerte." /> : (
            <table className="tableau"><thead><tr><th>Date</th><th>Alerte</th><th>Type</th><th>Destinataires</th></tr></thead>
              <tbody>{p.donnees.envoyes.map((x) => (
                <tr key={x.id}><td>{date(x.date)}</td><td><a href={`#/alertes/${x.id_alerte}`}>#{x.id_alerte}</a></td><td>{x.type_fraude}</td>
                  <td>{x.destinataires.map((d) => <div key={d.destinataire}>{d.destinataire} <Badge valeur={d.statut} type="statut" />
                    {d.date_lecture && <small> {date(d.date_lecture)}</small>}</div>)}</td></tr>))}</tbody></table>
          )}
        </Panneau>
      </div>
    </div>
  );
}
