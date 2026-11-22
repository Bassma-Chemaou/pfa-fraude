// Investigation.jsx – Page d'investigation d'une alerte (cœur de la plateforme).
// Score, motifs, détails de la transaction, chronologie, réseau, historique, actions, partage.
import { useCallback, useState } from "react";
import { api, date, montant, nb, TRANSITIONS } from "../api";
import { aller, useApp } from "../App";
import { Badge, Chargement, Erreur, Fenetre, Jauge, Panneau, useDonnees, Vide } from "../composants/Elements";
import { BarresPourcentage } from "../composants/Graphiques";
import GrapheReseau from "../composants/GrapheReseau";

export default function Investigation({ id }) {
  const { notifier } = useApp();
  const alerte = useDonnees(() => api(`/api/alertes/${id}`), [id]);
  const a = alerte.donnees;
  const t = a?.transaction;
  const [centre, setCentre] = useState(null);
  const compteGraphe = centre || t?.compte_destinataire || a?.comptes?.[0];
  const graphe = useDonnees(() => (compteGraphe ? api(`/api/graphe/${compteGraphe}`) : Promise.resolve(null)), [compteGraphe]);
  const detailTx = useDonnees(() => (t ? api(`/api/transactions/${t.id}`) : Promise.resolve(null)), [t?.id]);
  const profil = useDonnees(() => (t ? api(`/api/comptes/${t.compte_destinataire}`) : Promise.resolve(null)), [t?.compte_destinataire]);
  const [partage, setPartage] = useState(false);
  const surClicTransaction = useCallback((idTx) => aller(`transactions/${idTx}`), []);

  if (alerte.chargement && !a) return <Chargement />;
  if (alerte.erreur) return <Erreur message={alerte.erreur} />;

  return (
    <div className="page">
      <div className="fil"><a href="#/alertes">Alertes</a> › Alerte #{a.id}</div>
      <div className="titre-page">
        <h1>⚠ Alerte de fraude #{a.id} <span className={`badge ${{ "Élevé": "rouge", "Modéré": "orange" }[a.niveau] || ""}`}>Risque {a.niveau.toLowerCase()}</span></h1>
        <div className="simulation"><Badge valeur={a.statut} type="statut" />
          {a.assignee && <span>Suivie par {a.assignee}</span>}
          <button onClick={() => setPartage(true)}>✉ Partager</button></div>
      </div>
      <p className="sous-titre">Créée le {date(a.date_creation)} · Modèle : {a.prediction?.version_modele || "Structure du graphe"}
        {a.structure && <> · Structure : {a.structure.type}</>}</p>

      <div className="grille-3">
        <Panneau titre="Indicateur de risque">
          {a.prediction ? <Jauge valeur={a.prediction.score} niveau={a.niveau} /> : <div className="vide">Alerte de groupe (structure)</div>}
          <div className="centre"><Badge valeur={a.niveau} /></div>
          <p className="aide">Score entre 0 et 1 servant à classer les transactions ; ce n'est pas une probabilité de fraude.</p>
        </Panneau>
        <Panneau titre="Motifs de signalement">
          {a.motifs_modele.length ? <BarresPourcentage elements={a.motifs_modele} /> : <Vide texte="—" />}
          {a.structures_liees.length > 0 && <>
            <h4>Contexte : structures du graphe</h4>
            <BarresPourcentage elements={a.structures_liees} />
          </>}
        </Panneau>
        <Actions alerte={a} surChangement={alerte.recharger} notifier={notifier} />
      </div>

      <div className="grille-3">
        {t ? (
          <Panneau titre="Détails de la transaction">
            <dl className="details">
              <dt>ID transaction</dt><dd><a href={`#/transactions/${t.id}`}>{t.id}</a></dd>
              <dt>Date et heure</dt><dd>{date(t.date_heure)}</dd>
              <dt>Type d'opération</dt><dd><span className="badge bleu">{t.type}</span></dd>
              <dt>Compte émetteur</dt><dd><a href={`#/graphe/${t.compte_emetteur}`}>{t.compte_emetteur}</a></dd>
              <dt>Compte destinataire</dt><dd><a href={`#/graphe/${t.compte_destinataire}`}>{t.compte_destinataire}</a></dd>
              <dt>Montant</dt><dd className="montant-fort">{montant(t.montant)}</dd>
              <dt>Solde avant (émetteur)</dt><dd>{montant(t.solde_avant_emetteur)}</dd>
              <dt>Solde après (émetteur)</dt><dd>{montant(t.solde_apres_emetteur)}</dd>
              <dt>Statut du modèle</dt><dd><Badge valeur={a.prediction?.statut_modele} type="statut" /> ({a.prediction?.score.toFixed(3)})</dd>
            </dl>
          </Panneau>
        ) : (
          <Panneau titre="Transactions du groupe">
            <ul className="chrono">{(a.transactions_du_groupe || []).map((x) => (
              <li key={x.id}><span>{date(x.date_heure)}</span> {x.type} {x.compte_emetteur} → {x.compte_destinataire} <strong>{montant(x.montant)}</strong></li>
            ))}</ul>
          </Panneau>
        )}
        <Panneau titre="Chronologie des opérations associées">
          {detailTx.donnees ? (
            <ul className="chrono">
              {detailTx.donnees.chronologie.map((x) => (
                <li key={x.id} className={x.id === t.id ? "courant" : ""} onClick={() => aller(`transactions/${x.id}`)}>
                  <span>{date(x.date_heure).slice(11)}</span>
                  <span className="chrono-type">{x.type}</span>
                  <span className="petit">{x.compte_emetteur} → {x.compte_destinataire}</span>
                  <strong>{montant(x.montant)}</strong>
                  {x.niveau && x.niveau !== "Faible" && <Badge valeur={x.niveau} />}
                </li>
              ))}
            </ul>
          ) : t ? <Chargement /> : <Vide texte="—" />}
        </Panneau>
        <Panneau titre={`Profil du compte destinataire`}>
          {profil.donnees ? (
            <div className="profil">
              <div><span>Réceptions</span><strong>{nb(profil.donnees.receptions.nombre)}</strong></div>
              <div><span>Montant moyen reçu</span><strong>{montant(profil.donnees.receptions.montant_moyen)}</strong></div>
              <div><span>Montant max reçu</span><strong>{montant(profil.donnees.receptions.montant_max)}</strong></div>
              <div><span>Émetteurs distincts</span><strong>{nb(profil.donnees.receptions.partenaires)}</strong></div>
              <div><span>Envois</span><strong>{nb(profil.donnees.envois.nombre)}</strong></div>
              <div><span>Alertes liées</span><strong>{nb(profil.donnees.alertes.length)}</strong></div>
            </div>
          ) : <Vide texte="—" />}
          <p className="aide">Opérations déjà analysées par la plateforme (période simulée).</p>
        </Panneau>
      </div>

      <div className="grille-2">
        <Panneau titre={`Réseau de transactions autour de ${compteGraphe || "—"}`}
                 actions={centre && <button onClick={() => setCentre(null)}>Recentrer</button>}>
          {graphe.donnees ? <GrapheReseau graphe={graphe.donnees} hauteur={340} surClicCompte={setCentre}
                                          surClicTransaction={surClicTransaction} /> : <Chargement />}
        </Panneau>
        <div className="colonne">
          <Panneau titre="Historique des actions">
            <ul className="historique">
              {a.historique.map((h) => (
                <li key={h.id}><small>{date(h.date)} · {h.utilisateur}</small>
                  <div><strong>{h.action}</strong>{h.nouveau_statut && <> → <Badge valeur={h.nouveau_statut} type="statut" /></>}</div>
                  {h.commentaire && <p>{h.commentaire}</p>}</li>
              ))}
            </ul>
          </Panneau>
          {a.notifications.length > 0 && (
            <Panneau titre="Notification du client (simulée)">
              {a.notifications.map((n) => <div key={n.id} className="notification-client">
                <small>{n.canal} à {n.destinataire} · {n.statut_envoi}</small><p>{n.message}</p></div>)}
            </Panneau>
          )}
          {a.partages.length > 0 && (
            <Panneau titre="Partages et accusés de réception">
              {a.partages.map((p) => <div key={p.id} className="partage-ligne">
                <small>{date(p.date)} · {p.expediteur} · {p.type_fraude}</small>
                <div>{p.destinataires.map((d) => <span key={d.destinataire}>{d.destinataire} <Badge valeur={d.statut} type="statut" /> </span>)}</div>
              </div>)}
            </Panneau>
          )}
        </div>
      </div>
      {partage && <FenetrePartage alerte={a} surFermeture={() => setPartage(false)}
                                  surPartage={() => { setPartage(false); alerte.recharger(); }} notifier={notifier} />}
    </div>
  );
}

function Actions({ alerte, surChangement, notifier }) {
  const [commentaire, setCommentaire] = useState("");
  const [erreur, setErreur] = useState(null);
  const possibles = TRANSITIONS[alerte.statut];
  const action = async (statut) => {
    setErreur(null);
    try {
      if (statut) await api(`/api/alertes/${alerte.id}/statut`, { methode: "POST", corps: { statut, commentaire: commentaire || null } });
      else await api(`/api/alertes/${alerte.id}/commentaires`, { methode: "POST", corps: { texte: commentaire } });
      notifier(statut ? `Alerte ${alerte.id} : ${statut}` : "Commentaire ajouté", "succes");
      setCommentaire(""); surChangement();
    } catch (e) { setErreur(e.message); }
  };
  const libelles = { "En cours d'analyse": "Prendre en charge", "Confirmée": "⚠ Confirmer la fraude",
                     "Rejetée": "✓ Clôturer (non frauduleuse)", "Clôturée": "■ Clôturer le dossier" };
  return (
    <Panneau titre="Actions d'investigation">
      <textarea placeholder="Commentaire (obligatoire pour confirmer ou rejeter)" value={commentaire}
                onChange={(e) => setCommentaire(e.target.value)} rows={3} />
      <Erreur message={erreur} />
      <div className="boutons-actions">
        {possibles.map((s) => (
          <button key={s} className={s === "Confirmée" ? "danger" : s === "Rejetée" ? "succes" : "principal"} onClick={() => action(s)}>
            {libelles[s]}</button>
        ))}
        <button disabled={!commentaire.trim()} onClick={() => action(null)}>Ajouter le commentaire</button>
      </div>
      {possibles.length === 0 && <p className="aide">Alerte clôturée : plus aucune action possible.</p>}
      <p className="aide">Seul l'analyste confirme une fraude, après vérification. Toutes les actions sont tracées.</p>
    </Panneau>
  );
}

function FenetrePartage({ alerte, surFermeture, surPartage, notifier }) {
  const collegues = useDonnees(() => api("/api/collegues"), []);
  const types = useDonnees(() => api("/api/alertes/types-de-fraude"), []);
  const [choix, setChoix] = useState([]);
  const [type, setType] = useState("");
  const [message, setMessage] = useState("");
  const [confirmation, setConfirmation] = useState(false);
  const [erreur, setErreur] = useState(null);
  const basculer = (nom) => setChoix(choix.includes(nom) ? choix.filter((c) => c !== nom) : [...choix, nom]);
  const envoyer = async () => {
    try {
      await api(`/api/alertes/${alerte.id}/partages`, { methode: "POST", corps: { destinataires: choix, type_fraude: type, message } });
      notifier(`Fraude partagée avec succès avec ${choix.join(", ")}`, "succes");
      surPartage();
    } catch (e) { setErreur(e.message); setConfirmation(false); }
  };
  return (
    <Fenetre titre={`Partager l'alerte #${alerte.id}`} surFermeture={surFermeture}>
      {!confirmation ? (
        <>
          <h4>Destinataires</h4>
          <div className="choix-multiples">
            {(collegues.donnees || []).map((c) => (
              <label key={c.nom_utilisateur}><input type="checkbox" checked={choix.includes(c.nom_utilisateur)}
                     onChange={() => basculer(c.nom_utilisateur)} /> {c.nom_complet} <small>({c.role})</small></label>
            ))}
          </div>
          <label>Type de fraude<select value={type} onChange={(e) => setType(e.target.value)}>
            <option value="">— Choisir —</option>{(types.donnees || []).map((t) => <option key={t}>{t}</option>)}</select></label>
          <label>Message<textarea value={message} onChange={(e) => setMessage(e.target.value)} rows={3} /></label>
          <p className="aide">L'explication de l'alerte (motifs SHAP) est jointe automatiquement.</p>
          <Erreur message={erreur} />
          <div className="boutons-actions"><button onClick={surFermeture}>Annuler</button>
            <button className="principal" disabled={!choix.length || !type} onClick={() => setConfirmation(true)}>Continuer</button></div>
        </>
      ) : (
        <>
          <p><strong>Confirmer le partage ?</strong></p>
          <ul><li>Alerte #{alerte.id} ({alerte.niveau})</li><li>Type de fraude : {type}</li>
            <li>Destinataires : {choix.join(", ")}</li>{message && <li>Message : « {message} »</li>}</ul>
          <div className="boutons-actions"><button onClick={() => setConfirmation(false)}>Modifier</button>
            <button className="principal" onClick={envoyer}>Confirmer le partage</button></div>
        </>
      )}
    </Fenetre>
  );
}
