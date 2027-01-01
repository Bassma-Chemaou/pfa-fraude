// TableauDeBord.jsx – Indicateurs, alertes en temps réel, graphiques (cahier des charges §10.1, consigne temps réel).
import { useEffect } from "react";
import { api, montant, nb, date } from "../api";
import { aller, useApp } from "../App";
import { Badge, Carte, Chargement, Erreur, Panneau, useDonnees, Vide } from "../composants/Elements";
import { Barres, CourbeTemporelle, court, Lecture } from "../composants/Graphiques";
import { Alerte, Bouclier, Cloche, Echange } from "../composants/Icones";

const COULEUR_NIVEAU = { "Élevé": "#D92D3A", "Modéré": "#E08A00", "Faible": "#12A150" };

export default function TableauDeBord() {
  const { alertesDirect, horloge, estAdmin, enqueteur, voitAlertes, notifier, reponsesClients } = useApp();
  const ouvrir = (chemin) => { if (voitAlertes) aller(chemin); };  // analyste et administrateur ouvrent les alertes
  const stats = useDonnees(() => api("/api/statistiques/tableau-de-bord"), []);
  const temps = useDonnees(() => api("/api/analyse-temporelle?granularite=heure"), []);
  const simu = useDonnees(() => api("/api/simulation/etat"), []);

  // Actualiser les indicateurs à chaque nouvelle heure analysée
  useEffect(() => {
    if (horloge) { stats.recharger(); temps.recharger(); simu.recharger(); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [horloge?.step]);
  useEffect(() => { if (reponsesClients) stats.recharger();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reponsesClients]);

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
        <div><h1>Tableau de bord</h1><p className="sous-titre" style={{ marginTop: 4 }}>Vue d'ensemble de l'activité et des alertes de fraude.</p></div>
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
        <Carte titre="Transactions analysées" valeur={nb(s.transactions_analysees)} sousTitre="depuis le début de la simulation"
               couleur="sombre" icone={<Echange taille={20} />} />
        <Carte titre="Transactions suspectes" valeur={nb(s.transactions_suspectes)}
               sousTitre={`${s.taux_suspectes_pct.toLocaleString("fr-FR")} % des transactions`} couleur="orange" icone={<Alerte taille={20} />} />
        <Carte titre="Alertes en attente" valeur={nb(s.alertes_en_attente)} sousTitre={`${nb(s.alertes_par_niveau["Élevé"] || 0)} alertes élevées au total`}
               couleur="rouge" icone={<Cloche taille={20} />} />
        <Carte titre="Montant suspect" valeur={`${court(s.montant_suspect_total)} DH`} sousTitre="total des transactions suspectes" couleur="violet" icone="DH" />
        <Carte titre="Réponses des clients" valeur={nb((s.reponses_clients["Contestée"] || 0) + (s.reponses_clients["Reconnue"] || 0))}
               sousTitre={`${nb(s.reponses_clients["Contestée"] || 0)} « ce n'est pas moi » · ${nb(s.reponses_clients["Reconnue"] || 0)} « c'est moi »`}
               couleur="vert" icone={<Bouclier taille={20} />} />
      </div>

      <div className="grille-2">
        <Panneau titre="Alertes en temps réel" actions={voitAlertes && <a href="#/alertes">Voir toutes les alertes →</a>}>
          {alertesDirect.length === 0
            ? <Vide texte="Aucune nouvelle alerte depuis l'ouverture de la page. Démarrer la simulation pour voir les alertes arriver." />
            : (
              <ul className="flux">
                {alertesDirect.slice(0, 12).map((a) => (
                  <li key={a.id} onClick={() => ouvrir(`alertes/${a.id}`)} className={`flux-${a.niveau === "Élevé" ? "rouge" : "orange"}`}>
                    <div><strong>Alerte {a.id} · {a.type}</strong>
                      <small>{date(a.date_heure)} · {a.comptes.slice(0, 2).join(" → ")}</small>
                      <small className="motif">{a.motif_principal}</small></div>
                    <div className="flux-droite"><strong>{montant(a.montant)}</strong><Badge valeur={a.niveau} /></div>
                  </li>
                ))}
              </ul>
            )}
        </Panneau>
        <Panneau titre="Alertes par niveau et par statut">
          <Barres donnees={["Élevé", "Modéré"].map((n) => ({ label: n, valeur: s.alertes_par_niveau[n] || 0, couleur: COULEUR_NIVEAU[n] }))}
                  hauteur={190} titreX="Niveau de risque" titreY="Nombre d'alertes" />
          <Lecture>chaque barre compte les alertes d'un niveau. La rouge (élevé) est à traiter en priorité.
            Les pastilles dessous indiquent où en est le traitement.</Lecture>
          <div className="statuts-ligne">
            {Object.entries(s.alertes_par_statut).map(([statut, n]) => (
              <span key={statut}><Badge valeur={statut} type="statut" /> {nb(n)}</span>
            ))}
          </div>
        </Panneau>
      </div>

      <div className="grille-2">
        <Panneau titre="Activité dans le temps" sousTitre="Montant échangé sur les 72 dernières heures analysées"
                 actions={enqueteur && <a href="#/temps">Analyse détaillée →</a>}>
          <CourbeTemporelle nomValeur="Montant total échangé" hauteur={250} titreX="Heure simulée (jour/mois heure)" titreY="Montant (DH)"
            points={serie.map((p) => ({ etiquette: `${p.periode.slice(8, 10)}/${p.periode.slice(5, 7)} ${p.periode.slice(11, 13)}h`,
              valeur: p.montant_total || 0, suspectes: p.suspectes,
              details: [`${nb(p.transactions)} transactions`, ...(p.suspectes ? [{ texte: `${nb(p.suspectes)} suspecte(s)`, rouge: true }] : [])] }))} />
          <Lecture>la ligne bleue montre l'argent échangé chaque heure. Un point rouge signale une heure avec des opérations
            suspectes ; plus il est gros, plus il y en a. Passez la souris sur la courbe pour le détail.</Lecture>
        </Panneau>
        <Panneau titre="Transactions analysées par type d'opération">
          <Barres donnees={Object.entries(s.transactions_par_type).map(([t, n]) => ({ label: t, valeur: n }))}
                  titreX="Type d'opération" titreY="Nombre de transactions" />
          <Lecture>chaque barre compte les opérations d'un type. Seuls les virements (TRANSFER) et les retraits (CASH_OUT)
            contiennent des fraudes dans les données.</Lecture>
        </Panneau>
      </div>
    </div>
  );
}
