// Administration.jsx – Espace Administrateur (cahier des charges §5.1) : simulation, utilisateurs,
// paramètres de la simulation, import CSV, journal d'activité.
// Version 2 : l'évaluation du modèle et les seuils de risque sont passés à l'Expert technique (page Modèle IA).
import { useEffect, useState } from "react";
import { api, date, nb } from "../api";
import { useApp } from "../App";
import { Badge, Carte, Chargement, Erreur, Panneau, useDonnees } from "../composants/Elements";
import { Lecture } from "../composants/Graphiques";

const ONGLETS = ["Simulation", "Utilisateurs", "Paramètres", "Import CSV", "Journal"];
const ROLES = ["Analyste", "Expert technique", "Administrateur", "Client"];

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
    </div>
  );
}

// Onglet Simulation : rejoue les transactions PaySim de la période de test, heure par heure,
// comme si elles arrivaient en direct du système de paiement de la banque.
const VITESSES = [{ libelle: "Lente", valeur: 0.5, aide: "1 heure simulée toutes les 2 s" },
                  { libelle: "Normale", valeur: 2, aide: "2 heures simulées par seconde" },
                  { libelle: "Rapide", valeur: 10, aide: "10 heures simulées par seconde" }];

function Simulation() {
  const { notifier, horloge } = useApp();
  const etat = useDonnees(() => api("/api/simulation/etat"), []);
  const [heures, setHeures] = useState(24);
  const [occupe, setOccupe] = useState(null);
  useEffect(() => { if (horloge) etat.recharger(); // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [horloge?.step]);
  const e = etat.donnees;

  const lancer = async (action, libelle) => {
    if (action === "reinitialiser" && !window.confirm("Tout recommencer ? Les analyses, les alertes, les décisions des analystes, " +
        "les réponses des clients et les partages seront effacés. Les transactions et les comptes sont conservés.")) return;
    setOccupe(libelle);
    try {
      const chemin = action === "preanalyser"
        ? `/api/simulation/preanalyser?jusqu_au_step=${e.prochain_step + Math.max(1, heures) - 1}` : `/api/simulation/${action}`;
      const r = await api(chemin, { methode: "POST" });
      notifier(action === "preanalyser" ? `${nb(heures)} heure(s) analysée(s) : ${nb(r.transactions_analysees)} transactions, ${nb(r.alertes_creees)} alertes créées`
                                        : `${libelle} : effectué`, "succes");
      etat.recharger();
    } catch (err) { notifier(err.message, "danger"); } finally { setOccupe(null); }
  };
  const changerVitesse = async (v) => {
    try { await api("/api/parametres/vitesse_simulation", { methode: "PUT", corps: { valeur: String(v) } }); etat.recharger(); }
    catch (err) { notifier(err.message, "danger"); }
  };

  if (!e) return etat.erreur ? <Erreur message={etat.erreur} /> : <Chargement />;
  const totalHeures = e.dernier_step - e.premier_step + 1;
  const faites = e.prochain_step === null ? totalHeures : e.prochain_step - e.premier_step;
  const pct = Math.round((faites / totalHeures) * 100);
  const termine = e.prochain_step === null;
  const restantes = totalHeures - faites;

  return (
    <div className="colonne">
      <div className="note or">
        <strong>À quoi sert la simulation ? </strong>Les données PaySim sont des transactions passées : aucune banque ne nous les envoie
        en direct. La simulation les <strong>rejoue heure par heure</strong>, comme si elles arrivaient du système de paiement.
        À chaque heure, le modèle d'IA analyse les nouvelles transactions, crée les alertes et les envoie aussitôt aux analystes
        (et au client concerné). C'est ce qui fait vivre le « temps réel » de la plateforme.
      </div>

      <Panneau titre="Où en est la simulation ?" sousTitre={`Période rejouée : du ${date(e.date_debut)} au ${date(e.date_fin)} (${nb(totalHeures)} heures, ≈ ${Math.round(totalHeures / 24)} jours)`}>
        <div className="progression-simulation">
          <div className="progression-entete">
            <span className={`etat-direct ${e.en_cours ? "actif" : ""}`}><span className="point" />
              {e.en_cours ? "En cours : les heures défilent" : termine ? "Terminée" : "À l'arrêt"}</span>
            <strong className="num">{pct} %</strong>
          </div>
          <div className="piste-progression"><i style={{ width: `${pct}%` }} /></div>
          <div className="progression-legende">
            <span>{nb(faites)} heure(s) déjà analysée(s)</span>
            <span>{termine ? "Toutes les heures ont été analysées" : `Prochaine heure : ${date(e.date_heure_simulee)} · ${nb(restantes)} heure(s) restante(s)`}</span>
          </div>
        </div>
        <div className="grille-kpi" style={{ marginTop: 14 }}>
          <Carte titre="Transactions analysées" valeur={nb(e.transactions_total - e.transactions_restantes)} sousTitre={`sur ${nb(e.transactions_total)}`} couleur="sombre" />
          <Carte titre="Transactions à venir" valeur={nb(e.transactions_restantes)} sousTitre="pas encore arrivées" />
          <Carte titre="Alertes créées" valeur={nb(e.alertes)} sousTitre="envoyées aux analystes" couleur="rouge" />
        </div>
      </Panneau>

      <div className="grille-3">
        <Panneau titre="1. Rejouer en direct" sousTitre="Pour la démonstration">
          <p className="petit" style={{ marginTop: 0 }}>Les heures défilent toutes seules ; les alertes apparaissent en temps réel sur
            le tableau de bord de l'analyste.</p>
          <label className="petit" style={{ display: "block", marginBottom: 6, fontWeight: 700 }}>Vitesse</label>
          <div className="segment" style={{ marginBottom: 6 }}>
            {VITESSES.map((v) => <button key={v.valeur} className={e.vitesse === v.valeur ? "actif" : ""} onClick={() => changerVitesse(v.valeur)}>{v.libelle}</button>)}
          </div>
          <p className="petit" style={{ margin: "0 0 12px" }}>{(VITESSES.find((v) => v.valeur === e.vitesse) || { aide: `${e.vitesse} heure(s) simulée(s) par seconde` }).aide}</p>
          {e.en_cours ? <button onClick={() => lancer("arreter", "Arrêt")}>⏸ Mettre en pause</button>
                      : <button className="principal" disabled={termine || !!occupe} onClick={() => lancer("demarrer", "Démarrage")}>▶ Démarrer</button>}
        </Panneau>
        <Panneau titre="2. Avancer d'un coup" sousTitre="Pour avoir un historique avant de présenter">
          <p className="petit" style={{ marginTop: 0 }}>Analyse immédiatement plusieurs heures, sans attendre. Utile pour que le tableau
            de bord et les alertes ne soient pas vides au début de la démonstration.</p>
          <label className="petit" style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 12, fontWeight: 700 }}>
            Analyser les
            <input type="number" min="1" max={restantes || 1} value={heures} style={{ width: 80 }} onChange={(ev) => setHeures(Math.max(1, +ev.target.value))} />
            prochaines heures
          </label>
          <button disabled={e.en_cours || termine || !!occupe} onClick={() => lancer("preanalyser", "Analyse rapide")}>Analyser maintenant</button>
          {e.en_cours && <p className="petit">Mettez d'abord la simulation en pause.</p>}
        </Panneau>
        <Panneau titre="3. Tout recommencer" sousTitre="Pour rejouer depuis le début">
          <p className="petit" style={{ marginTop: 0 }}>Efface les analyses, les alertes, les décisions, les réponses des clients et les
            partages. Les transactions et les comptes sont gardés : la simulation repart de la première heure.</p>
          <button className="danger" disabled={e.en_cours || !!occupe} onClick={() => lancer("reinitialiser", "Réinitialisation")}>Réinitialiser les analyses</button>
        </Panneau>
      </div>
      {occupe && <Chargement texte={`${occupe} en cours… (peut prendre quelques minutes)`} />}
      <Lecture>la barre montre la part de la période de test déjà rejouée. Pour une démonstration : « Avancer d'un coup » de
        24 heures, puis « Démarrer » en vitesse lente, et ouvrir le tableau de bord en analyste dans une autre fenêtre.</Lecture>
    </div>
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
                            onChange={(e) => modifier(u, { role: e.target.value })}>{ROLES.map((r) => <option key={r}>{r}</option>)}</select></td>
                <td><button disabled={u.nom_utilisateur === utilisateur.nom_utilisateur} onClick={() => modifier(u, { actif: !u.actif })}>
                  {u.actif ? "Actif – désactiver" : "Inactif – activer"}</button></td>
                <td>{date(u.cree_le)}</td></tr>))}</tbody></table>
        )}
      </Panneau>
      <Panneau titre="Créer un utilisateur">
        <form className="formulaire" onSubmit={creer}>
          <label>Rôle<select value={nouvel.role} onChange={champ("role")}>{ROLES.map((r) => <option key={r}>{r}</option>)}</select></label>
          <label>{nouvel.role === "Client" ? "Numéro de compte PaySim (ex. C1231006815)" : "Nom d'utilisateur"}
            <input value={nouvel.nom_utilisateur} onChange={champ("nom_utilisateur")} required /></label>
          <label>Nom complet<input value={nouvel.nom_complet} onChange={champ("nom_complet")} required /></label>
          <label>Mot de passe (8 caractères minimum)<input type="password" value={nouvel.mot_de_passe} onChange={champ("mot_de_passe")} required /></label>
          {nouvel.role === "Client" && <p className="aide" style={{ margin: 0 }}>Le client se connecte avec son numéro de compte : il ne verra que les opérations de ce compte.</p>}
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
    <Panneau titre="Paramètres" sousTitre="Les seuils de risque sont réglés par l'Expert technique (page Modèle IA)">
      {!params.donnees ? <Chargement /> : (
        <table className="tableau"><thead><tr><th>Paramètre</th><th>Description</th><th>Valeur</th><th /></tr></thead>
          <tbody>{Object.entries(params.donnees).map(([cle, p]) => (
            <tr key={cle}><td><code>{cle}</code></td><td>{p.description}</td>
              <td>{cle.startsWith("seuil")
                ? <span className="num">{p.valeur}</span>
                : <input value={valeurs[cle] ?? p.valeur} onChange={(e) => setValeurs({ ...valeurs, [cle]: e.target.value })} />}</td>
              <td>{cle.startsWith("seuil") ? <Badge valeur="Expert technique" type="statut" />
                : <button disabled={valeurs[cle] === undefined || valeurs[cle] === p.valeur} onClick={() => enregistrer(cle)}>Enregistrer</button>}</td></tr>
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
