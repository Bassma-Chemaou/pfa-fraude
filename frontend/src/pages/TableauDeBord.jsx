// TableauDeBord.jsx – Indicateurs, alertes en temps réel, graphiques (cahier des charges §10.1, consigne temps réel).
import { useEffect } from "react";
import { api, montant, nb, date } from "../api";
import { aller, useApp } from "../App";
import { Badge, Carte, Chargement, Erreur, Panneau, useDonnees, Vide } from "../composants/Elements";
import { Barres, Courbes } from "../composants/Graphiques";
import { Cloche } from "../composants/Icones";

const COULEUR_NIVEAU = { "Élevé": "#dc2626", "Modéré": "#ea580c", "Faible": "#16a34a" };

export default function TableauDeBord() {
  const { alertesDirect, horloge, estAdmin, notifier } = useApp();
  const stats = useDonnees(() => api("/api/statistiques/tableau-de-bord"), []);
  const temps = useDonnees(() => api("/api/analyse-temporelle?granularite=heure"), []);
  const simu = useDonnees(() => api("/api/simulation/etat"), []);

  // Actualiser les indicateurs à chaque nouvelle heure analysée
  useEffect(() => {
    if (horloge) { stats.recharger(); temps.recharger(); simu.recharger(); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [horloge?.step]);

  const piloter = async (action) => {
    try { await api(`/api/simulation/${action}`, { methode: "POST" }); simu.recharger(); }
    catch (e) { notifier(e.message, "danger"); }
  };

  if (stats.chargement && !stats.donnees) return <Chargement />;
  if (stats.erreur) return <Erreur message={stats.erreur} />;
  const s = stats.donnees;
  const serie = (temps.donnees?.serie || []).slice(-72);

  return (
    <div className="page">
      <div className="titre-page">
        <h1>Tableau de bord</h1>
        {simu.donnees && (
          <div className="simulation">
            <Badge valeur={simu.donnees.en_cours ? "En cours" : "À l'arrêt"} type="statut" />
            <span>Prochaine heure : {date(simu.donnees.date_heure_simulee)}</span>
            {estAdmin && (simu.donnees.en_cours
              ? <button onClick={() => piloter("arreter")}>⏸ Arrêter la simulation</button>
              : <button className="principal" onClick={() => piloter("demarrer")}>▶ Démarrer la simulation</button>)}
          </div>
        )}
      </div>

      <div className="grille-kpi">
        <Carte titre="Transactions analysées" valeur={nb(s.transactions_analysees)} icone="⇄" />
        <Carte titre="Transactions suspectes" valeur={nb(s.transactions_suspectes)}
               sousTitre={`${s.taux_suspectes_pct.toLocaleString("fr-FR")} % des transactions`} couleur="orange" icone="⚠" />
        <Carte titre="Alertes en attente" valeur={nb(s.alertes_en_attente)} sousTitre="Nouvelles ou en cours d'analyse"
               couleur="rouge" icone={<Cloche />} />
        <Carte titre="Montant suspect" valeur={montant(s.montant_suspect_total)} couleur="violet" icone="DH" />
        <Carte titre="Clients notifiés" valeur={nb(s.notifications_envoyees)} sousTitre="Courriels simulés" couleur="vert" icone="✉" />
      </div>

      <div className="grille-2">
        <Panneau titre="Alertes en temps réel" actions={<a href="#/alertes">Voir toutes les alertes →</a>}>
          {alertesDirect.length === 0
            ? <Vide texte="Aucune nouvelle alerte depuis l'ouverture de la page. Démarrer la simulation pour voir les alertes arriver." />
            : (
              <ul className="flux">
                {alertesDirect.slice(0, 12).map((a) => (
                  <li key={a.id} onClick={() => aller(`alertes/${a.id}`)} className={`flux-${a.niveau === "Élevé" ? "rouge" : "orange"}`}>
                    <div><Badge valeur={a.niveau} /> <strong>Alerte {a.id}</strong> · {a.type} · {montant(a.montant)}</div>
                    <small>{date(a.date_heure)} · {a.comptes.slice(0, 2).join(" → ")}</small>
                    <small className="motif">{a.motif_principal}</small>
                  </li>
                ))}
              </ul>
            )}
        </Panneau>
        <Panneau titre="Alertes par niveau et par statut">
          <Barres donnees={["Élevé", "Modéré"].map((n) => ({ label: n, valeur: s.alertes_par_niveau[n] || 0, couleur: COULEUR_NIVEAU[n] }))}
                  hauteur={160} />
          <div className="statuts-ligne">
            {Object.entries(s.alertes_par_statut).map(([statut, n]) => (
              <span key={statut}><Badge valeur={statut} type="statut" /> {nb(n)}</span>
            ))}
          </div>
        </Panneau>
      </div>

      <div className="grille-2">
        <Panneau titre="Évolution des transactions (72 dernières heures analysées)">
          <Courbes etiquettes={serie.map((p) => p.periode.slice(8, 13).replace("T", " ") + "h")}
                   series={[
                     { nom: "Transactions", couleur: "#2f5bea", valeurs: serie.map((p) => p.transactions) },
                     { nom: "Suspectes", couleur: "#dc2626", valeurs: serie.map((p) => p.suspectes), axe: "droite" },
                   ]} />
        </Panneau>
        <Panneau titre="Transactions analysées par type d'opération">
          <Barres donnees={Object.entries(s.transactions_par_type).map(([t, n]) => ({ label: t, valeur: n }))} />
        </Panneau>
      </div>
    </div>
  );
}
