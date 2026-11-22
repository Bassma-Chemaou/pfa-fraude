// Administration.jsx – Espace Administrateur (cahier des charges §5.1) : simulation, utilisateurs,
// paramètres, import CSV, journal d'activité, évaluation du modèle.
import { useState } from "react";
import { api, date, nb } from "../api";
import { useApp } from "../App";
import { Badge, Carte, Chargement, Erreur, Panneau, useDonnees } from "../composants/Elements";

const ONGLETS = ["Simulation", "Utilisateurs", "Paramètres", "Import CSV", "Journal", "Évaluation"];

export default function Administration() {
  const [onglet, setOnglet] = useState(ONGLETS[0]);
  return (
    <div className="page">
      <div className="titre-page"><h1>Administration</h1></div>
      <div className="onglets">{ONGLETS.map((o) => <button key={o} className={o === onglet ? "actif" : ""} onClick={() => setOnglet(o)}>{o}</button>)}</div>
      {onglet === "Simulation" && <Simulation />}
      {onglet === "Utilisateurs" && <Utilisateurs />}
      {onglet === "Paramètres" && <Parametres />}
      {onglet === "Import CSV" && <ImportCsv />}
      {onglet === "Journal" && <Journal />}
      {onglet === "Évaluation" && <Evaluation />}
    </div>
  );
}

function Simulation() {
  const { notifier } = useApp();
  const etat = useDonnees(() => api("/api/simulation/etat"), []);
  const [jusqua, setJusqua] = useState(null);
  const [occupe, setOccupe] = useState(null);
  const lancer = async (action, libelle) => {
    if (action === "reinitialiser" && !window.confirm("Effacer toutes les analyses, alertes, notifications et partages ?")) return;
    setOccupe(libelle);
    try {
      const chemin = action === "preanalyser" ? `/api/simulation/preanalyser?jusqu_au_step=${jusqua ?? etat.donnees.prochain_step + 23}` : `/api/simulation/${action}`;
      const r = await api(chemin, { methode: "POST" });
      notifier(action === "preanalyser" ? `Pré-analyse : ${nb(r.transactions_analysees)} transactions, ${nb(r.alertes_creees)} alertes` : `${libelle} : effectué`, "succes");
      etat.recharger();
    } catch (e) { notifier(e.message, "danger"); } finally { setOccupe(null); }
  };
  const e = etat.donnees;
  return (
    <Panneau titre="Flux de transactions simulé">
      {!e ? <Chargement /> : (
        <>
          <div className="grille-kpi">
            <Carte titre="État" valeur={e.en_cours ? "En cours" : "À l'arrêt"} couleur={e.en_cours ? "vert" : ""} />
            <Carte titre="Prochaine heure" valeur={e.prochain_step ?? "terminé"} sousTitre={date(e.date_heure_simulee)} />
            <Carte titre="Dernière heure" valeur={e.dernier_step} />
            <Carte titre="Transactions à analyser" valeur={nb(e.transactions_restantes)} />
          </div>
          <div className="boutons-actions">
            {e.en_cours ? <button onClick={() => lancer("arreter", "Arrêt")}>⏸ Arrêter</button>
                        : <button className="principal" onClick={() => lancer("demarrer", "Démarrage")}>▶ Démarrer</button>}
            <label className="en-ligne">Pré-analyser jusqu'à l'heure (step)
              <input type="number" value={jusqua ?? (e.prochain_step ? e.prochain_step + 23 : "")} onChange={(ev) => setJusqua(+ev.target.value)} /></label>
            <button disabled={e.en_cours || !!occupe} onClick={() => lancer("preanalyser", "Pré-analyse")}>Pré-analyser</button>
            <button className="danger" disabled={e.en_cours || !!occupe} onClick={() => lancer("reinitialiser", "Réinitialisation")}>Réinitialiser les analyses</button>
          </div>
          {occupe && <Chargement texte={`${occupe} en cours… (peut prendre quelques minutes)`} />}
          <p className="aide">La vitesse de la simulation se règle dans l'onglet Paramètres (heures simulées par seconde).</p>
        </>
      )}
    </Panneau>
  );
}

function Utilisateurs() {
  const { notifier, utilisateur } = useApp();
  const liste = useDonnees(() => api("/api/utilisateurs"), []);
  const [nouvel, setNouvel] = useState({ nom_utilisateur: "", nom_complet: "", mot_de_passe: "", role: "Analyste" });
  const [erreur, setErreur] = useState(null);
  const creer = async (e) => {
    e.preventDefault(); setErreur(null);
    try { await api("/api/utilisateurs", { methode: "POST", corps: nouvel }); notifier("Utilisateur créé", "succes");
          setNouvel({ nom_utilisateur: "", nom_complet: "", mot_de_passe: "", role: "Analyste" }); liste.recharger(); }
    catch (err) { setErreur(err.message); }
  };
  const modifier = async (u, changement) => {
    try { await api(`/api/utilisateurs/${u.id}`, { methode: "PATCH", corps: changement }); liste.recharger(); }
    catch (err) { notifier(err.message, "danger"); }
  };
  const champ = (cle) => (e) => setNouvel({ ...nouvel, [cle]: e.target.value });
  return (
    <div className="grille-2">
      <Panneau titre="Utilisateurs">
        {!liste.donnees ? <Chargement /> : (
          <table className="tableau"><thead><tr><th>Utilisateur</th><th>Nom</th><th>Rôle</th><th>État</th><th>Créé le</th></tr></thead>
            <tbody>{liste.donnees.map((u) => (
              <tr key={u.id}><td>{u.nom_utilisateur}</td><td>{u.nom_complet}</td>
                <td><select value={u.role} disabled={u.nom_utilisateur === utilisateur.nom_utilisateur}
                            onChange={(e) => modifier(u, { role: e.target.value })}><option>Administrateur</option><option>Analyste</option></select></td>
                <td><button disabled={u.nom_utilisateur === utilisateur.nom_utilisateur} onClick={() => modifier(u, { actif: !u.actif })}>
                  {u.actif ? "Actif – désactiver" : "Inactif – activer"}</button></td>
                <td>{date(u.cree_le)}</td></tr>))}</tbody></table>
        )}
      </Panneau>
      <Panneau titre="Créer un utilisateur">
        <form className="formulaire" onSubmit={creer}>
          <label>Nom d'utilisateur<input value={nouvel.nom_utilisateur} onChange={champ("nom_utilisateur")} required /></label>
          <label>Nom complet<input value={nouvel.nom_complet} onChange={champ("nom_complet")} required /></label>
          <label>Mot de passe (8 caractères minimum)<input type="password" value={nouvel.mot_de_passe} onChange={champ("mot_de_passe")} required /></label>
          <label>Rôle<select value={nouvel.role} onChange={champ("role")}><option>Analyste</option><option>Administrateur</option></select></label>
          <Erreur message={erreur} />
          <button className="principal">Créer</button>
        </form>
      </Panneau>
    </div>
  );
}

function Parametres() {
  const { notifier } = useApp();
  const params = useDonnees(() => api("/api/parametres"), []);
  const [valeurs, setValeurs] = useState({});
  const enregistrer = async (cle) => {
    try { await api(`/api/parametres/${cle}`, { methode: "PUT", corps: { valeur: String(valeurs[cle]) } });
          notifier(`Paramètre « ${cle} » enregistré`, "succes"); params.recharger(); }
    catch (e) { notifier(e.message, "danger"); }
  };
  return (
    <Panneau titre="Paramètres de détection et de notification">
      {!params.donnees ? <Chargement /> : (
        <table className="tableau"><thead><tr><th>Paramètre</th><th>Description</th><th>Valeur</th><th /></tr></thead>
          <tbody>{Object.entries(params.donnees).map(([cle, p]) => (
            <tr key={cle}><td><code>{cle}</code></td><td>{p.description}</td>
              <td>{cle === "niveau_notification_client"
                ? <select value={valeurs[cle] ?? p.valeur} onChange={(e) => setValeurs({ ...valeurs, [cle]: e.target.value })}><option>Élevé</option><option>Modéré</option></select>
                : <input value={valeurs[cle] ?? p.valeur} onChange={(e) => setValeurs({ ...valeurs, [cle]: e.target.value })} />}</td>
              <td><button disabled={valeurs[cle] === undefined || valeurs[cle] === p.valeur} onClick={() => enregistrer(cle)}>Enregistrer</button></td></tr>
          ))}</tbody></table>
      )}
    </Panneau>
  );
}

function ImportCsv() {
  const imports = useDonnees(() => api("/api/imports"), []);
  const [fichier, setFichier] = useState(null);
  const [resultat, setResultat] = useState(null);
  const [erreur, setErreur] = useState(null);
  const [envoi, setEnvoi] = useState(false);
  const envoyer = async () => {
    setErreur(null); setResultat(null); setEnvoi(true);
    try { setResultat(await api("/api/imports", { methode: "POST", fichier })); }
    catch (e) { setErreur(e.message); }
    finally { setEnvoi(false); imports.recharger(); }
  };
  return (
    <div className="grille-2">
      <Panneau titre="Importer un fichier de transactions">
        <p className="aide">Format attendu (CSV, colonnes PaySim) : step, type, amount, nameOrig, oldbalanceOrg, newbalanceOrig,
          nameDest, oldbalanceDest, newbalanceDest, isFraud, isFlaggedFraud. Le fichier est contrôlé avant l'import.</p>
        <input type="file" accept=".csv" onChange={(e) => setFichier(e.target.files[0])} />
        <div className="boutons-actions"><button className="principal" disabled={!fichier || envoi} onClick={envoyer}>{envoi ? "Import…" : "Importer"}</button></div>
        <Erreur message={erreur && `Fichier refusé : ${erreur}`} />
        {resultat && <div className="message succes">Import accepté : {nb(resultat.transactions)} transactions
          ({nb(resultat.transactions_notees_par_le_modele)} notées par le modèle), heures {resultat.steps.join(" à ")}.
          {resultat.avertissements.length > 0 && <> Avertissements : {resultat.avertissements.join(" ; ")}</>}
          <br />Elles seront analysées par la simulation (ou la pré-analyse).</div>}
      </Panneau>
      <Panneau titre="Historique des imports">
        {!imports.donnees ? <Chargement /> : (
          <table className="tableau"><thead><tr><th>Date</th><th>Fichier</th><th>Par</th><th className="droite">Lignes</th><th>Statut</th></tr></thead>
            <tbody>{imports.donnees.map((i) => (
              <tr key={i.id} title={i.messages}><td>{date(i.date)}</td><td>{i.nom_fichier}</td><td>{i.utilisateur}</td>
                <td className="droite">{nb(i.nb_lignes)}</td><td><Badge valeur={i.statut} type="statut" /></td></tr>))}</tbody></table>
        )}
      </Panneau>
    </div>
  );
}

function Journal() {
  const journal = useDonnees(() => api("/api/journal?limite=200"), []);
  return (
    <Panneau titre="Journal d'activité (200 dernières opérations)" actions={<button onClick={journal.recharger}>Actualiser</button>}>
      {!journal.donnees ? <Chargement /> : (
        <table className="tableau"><thead><tr><th>Date</th><th>Utilisateur</th><th>Action</th><th>Détails</th></tr></thead>
          <tbody>{journal.donnees.map((l) => (
            <tr key={l.id} className={l.action === "Accès refusé" || l.action === "Échec de connexion" ? "ligne-alerte" : ""}>
              <td>{date(l.date)}</td><td>{l.utilisateur}</td><td>{l.action}</td><td className="petit">{l.details}</td></tr>))}</tbody></table>
      )}
    </Panneau>
  );
}

function Evaluation() {
  const ev = useDonnees(() => api("/api/statistiques/evaluation"), []);
  if (!ev.donnees) return ev.erreur ? <Erreur message={ev.erreur} /> : <Chargement />;
  const e = ev.donnees;
  return (
    <Panneau titre="Évaluation du modèle sur les transactions analysées">
      <p className="aide">Comparaison avec les étiquettes du jeu de données PaySim. Ces étiquettes servent uniquement à évaluer
        la plateforme ; elles ne sont jamais utilisées pour décider.</p>
      <div className="grille-kpi">
        <Carte titre="Fraudes réelles" valeur={nb(e.fraudes_reelles)} />
        <Carte titre="Fraudes détectées" valeur={nb(e.fraudes_detectees)} sousTitre={`Rappel : ${e.rappel_pct ?? "—"} %`} couleur="vert" />
        <Carte titre="Fraudes manquées" valeur={nb(e.fraudes_manquees)} couleur="rouge" />
        <Carte titre="Fausses alertes" valeur={nb(e.fausses_alertes)} sousTitre={`Précision : ${e.precision_pct ?? "—"} %`} couleur="orange" />
      </div>
      {Object.keys(e.decisions_des_analystes).length > 0 && (
        <table className="tableau"><thead><tr><th>Décision de l'analyste / réalité</th><th className="droite">Nombre</th></tr></thead>
          <tbody>{Object.entries(e.decisions_des_analystes).map(([k, v]) => <tr key={k}><td>{k}</td><td className="droite">{nb(v)}</td></tr>)}</tbody></table>
      )}
    </Panneau>
  );
}
