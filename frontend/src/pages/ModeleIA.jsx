// ModeleIA.jsx – Page de l'Expert technique : comment le modèle a été entraîné, tous les modèles
// comparés et leurs métriques, pourquoi ces métriques et ce modèle, le modèle final, SHAP,
// la structure de l'assistant (agent LLM), puis les seuils et l'évaluation en direct.
import { useState } from "react";
import { api, nb } from "../api";
import { useApp } from "../App";
import { Badge, Carte, Chargement, Erreur, Panneau, useDonnees } from "../composants/Elements";
import { BarresHorizontales, BarresPourcentage, Lecture } from "../composants/Graphiques";

const ONGLETS = ["Données et entraînement", "Métriques choisies", "Comparaison des modèles", "Modèle final",
                 "Explicabilité (SHAP)", "Assistant IA", "Seuils et évaluation"];
const COULEUR_GROUPE = { Temporel: "#E08A00", Transaction: "#2E5BFF", Graphe: "#6D4AFF" };
const pct = (v, d = 1) => (v === null || v === undefined ? "—" : `${(v * 100).toLocaleString("fr-FR", { maximumFractionDigits: d })} %`);
const dec = (v, d = 4) => (v === null || v === undefined ? "—" : v.toLocaleString("fr-FR", { minimumFractionDigits: d, maximumFractionDigits: d }));

export default function ModeleIA() {
  const [onglet, setOnglet] = useState(ONGLETS[0]);
  const r = useDonnees(() => api("/api/modele"), []);
  return (
    <div className="page">
      <div className="titre-page">
        <div><h1>Modèle IA</h1><p className="sous-titre" style={{ marginTop: 4 }}>Comment l'intelligence artificielle de la plateforme a été construite, comparée et choisie.</p></div>
        <Badge valeur="Expert technique" type="statut" />
      </div>
      <div className="onglets">{ONGLETS.map((o) => <button key={o} className={o === onglet ? "actif" : ""} onClick={() => setOnglet(o)}>{o}</button>)}</div>
      <Erreur message={r.erreur} />
      {!r.donnees ? !r.erreur && <Chargement /> : (
        <>
          {onglet === ONGLETS[0] && <Entrainement d={r.donnees.donnees} />}
          {onglet === ONGLETS[1] && <Metriques m={r.donnees.metriques} />}
          {onglet === ONGLETS[2] && <Comparaison a={r.donnees.algorithmes} e={r.donnees.experiences} apports={r.donnees.apports} />}
          {onglet === ONGLETS[3] && <ModeleFinal f={r.donnees.modele_final} />}
          {onglet === ONGLETS[4] && <Explicabilite x={r.donnees.explicabilite} />}
          {onglet === ONGLETS[5] && <AssistantIA a={r.donnees.assistant} />}
          {onglet === ONGLETS[6] && <SeuilsEvaluation f={r.donnees.modele_final} surChangement={r.recharger} />}
        </>
      )}
    </div>
  );
}

// ---------------------------------------------------------------------------
function Entrainement({ d }) {
  return (
    <>
      <Panneau titre="La démarche, étape par étape" sousTitre="Chaque étape correspond à un script du dossier ml/">
        <ol className="etapes">
          <li><strong>Exploration</strong>Comprendre PaySim : où, quand et comment la fraude apparaît.</li>
          <li><strong>Préparation</strong>Garder TRANSFER et CASH_OUT, nettoyer, découper dans le temps.</li>
          <li><strong>Comparaison</strong>Trois algorithmes testés sur les mêmes données.</li>
          <li><strong>Temps et graphe</strong>Nouvelles variables : succession des opérations et réseau des comptes.</li>
          <li><strong>Modèle final</strong>XGBoost à 13 variables, seuils de risque fixés sur la validation.</li>
          <li><strong>Explication</strong>SHAP traduit chaque décision en motifs lisibles.</li>
          <li><strong>Plateforme</strong>Le modèle analyse les transactions rejouées heure par heure.</li>
        </ol>
      </Panneau>
      <div className="grille-kpi">
        <Carte titre="Transactions PaySim" valeur={nb(d.transactions)} sousTitre={d.jeu.split(" – ")[0]} couleur="sombre" />
        <Carte titre="Fraudes" valeur={nb(d.fraudes)} sousTitre={`${d.taux_fraude_pct.toLocaleString("fr-FR")} % · ${d.ratio}`} couleur="rouge" />
        <Carte titre="Poids d'une fraude" valeur={`× ${d.desequilibre.poids}`} sousTitre="pendant l'entraînement" couleur="orange" />
        <Carte titre="Découpage" valeur="Chronologique" sousTitre="passé → futur, jamais au hasard" couleur="vert" />
      </div>
      <div className="grille-2">
        <Panneau titre="Où se trouve la fraude ?" sousTitre="Fraudes par type d'opération">
          <BarresHorizontales elements={Object.entries(d.fraudes_par_type).map(([t, v]) => ({ label: t, valeur: v, couleur: v ? "#D92D3A" : "#CBD3E3" }))}
                              format={nb} titreLignes="Type d'opération" titreValeurs="Nombre de fraudes" />
          <Lecture>une barre par type d'opération ; sa longueur est le nombre de fraudes. Seuls les virements et les retraits
            en contiennent : le modèle se concentre donc sur ces deux types.</Lecture>
          <p className="aide">{d.perimetre}</p>
        </Panneau>
        <Panneau titre="Découpage dans le temps" sousTitre="1 step = 1 heure simulée">
          <table className="tableau">
            <thead><tr><th>Ensemble</th><th>Heures</th><th className="droite">Lignes</th><th className="droite">Fraudes</th><th>Rôle</th></tr></thead>
            <tbody>{d.decoupage.map((x) => (
              <tr key={x.ensemble}><td><strong>{x.ensemble}</strong></td><td className="num">{x.steps}</td><td className="droite">{nb(x.lignes)}</td>
                <td className="droite">{nb(x.fraudes)}</td><td className="petit">{x.role}</td></tr>))}</tbody>
          </table>
          <p className="aide">{d.pourquoi_chronologique}</p>
        </Panneau>
      </div>
      <Panneau titre="Gérer le déséquilibre des classes">
        <div className="note or"><strong>Problème : </strong>{d.desequilibre.explication}</div>
        <p className="aide">{d.desequilibre.sous_echantillonnage}</p>
      </Panneau>
    </>
  );
}

// ---------------------------------------------------------------------------
function Metriques({ m }) {
  return (
    <Panneau titre="Les métriques choisies, et pourquoi" sousTitre="Adaptées à une fraude très rare (0,13 % des transactions)">
      <div className="grille-3">
        {m.map((x) => (
          <div key={x.nom} className={`metrique ${x.principale ? "principale" : ""}`}>
            <h5>{x.nom}{x.principale && <span className="badge or">Métrique principale</span>}</h5>
            <p>{x.definition}</p>
            <p className="pourquoi"><strong>Pourquoi : </strong>{x.pourquoi}</p>
          </div>
        ))}
      </div>
    </Panneau>
  );
}

// ---------------------------------------------------------------------------
function MiniMetriques({ x }) {
  return (
    <div className="mini-metriques">
      <div><span>PR-AUC</span><strong>{dec(x.pr_auc)}</strong></div>
      <div><span>Précision</span><strong>{pct(x.precision)}</strong></div>
      <div><span>Rappel</span><strong>{pct(x.rappel)}</strong></div>
      <div><span>F1</span><strong>{dec(x.f1, 3)}</strong></div>
      <div><span>Manquées</span><strong>{nb(x.fraudes_manquees)}</strong></div>
      <div><span>Fausses alertes</span><strong>{nb(x.fausses_alertes)}</strong></div>
    </div>
  );
}

function Comparaison({ a, e, apports }) {
  return (
    <>
      <Panneau titre="1. Trois algorithmes comparés" sousTitre={`${a.variables} · ${a.ensemble}`}>
        <div className="grille-3">
          {a.candidats.map((c) => (
            <div key={c.nom} className={`candidat ${c.nom === "XGBoost" ? "retenu" : ""}`}>
              <h5>{c.nom}{c.nom === "XGBoost" && <span className="badge or">Retenu pour la suite</span>}</h5>
              <p>{c.principe}</p>
              <p className="petit"><strong>Réglages : </strong>{c.reglages}</p>
              <MiniMetriques x={c} />
              <p className="petit">Temps d'entraînement : {c.temps_s} s</p>
            </div>
          ))}
        </div>
        <div className="colonne" style={{ marginTop: 14 }}>
          <div className="note"><strong>Résultat : </strong>{a.resultat}</div>
          <div className="note rouge"><strong>Pourquoi ce n'est pas suffisant : </strong>{a.diagnostic}</div>
          <div className="note or"><strong>Décision : </strong>{a.decision}</div>
        </div>
      </Panneau>

      <Panneau titre="2. Toutes les expériences, sur le même jeu de test" sousTitre="Test : 416 284 transactions, 4 007 fraudes · XGBoost avec les mêmes réglages">
        <table className="tableau">
          <thead><tr><th>Expérience</th><th>Variables</th><th className="droite">PR-AUC</th><th className="droite">Précision</th>
            <th className="droite">Rappel</th><th className="droite">F1</th><th className="droite">Manquées</th><th className="droite">Fausses alertes</th><th>Ce qu'on en retient</th></tr></thead>
          <tbody>{e.map((x) => (
            <tr key={x.code} className={x.retenu ? "retenu" : ""}>
              <td><strong>{x.nom}</strong></td><td className="petit">{x.variables}</td>
              <td className="droite">{dec(x.pr_auc)}</td><td className="droite">{pct(x.precision)}</td><td className="droite">{pct(x.rappel)}</td>
              <td className="droite">{dec(x.f1, 3)}</td><td className="droite">{nb(x.fraudes_manquees)}</td><td className="droite">{nb(x.fausses_alertes)}</td>
              <td className="petit">{x.commentaire}</td></tr>))}</tbody>
        </table>
        <p className="aide">Les expériences « Complet » utilisent les soldes (artefact de PaySim) : elles sont données pour comparaison,
          pas pour la plateforme. La ligne dorée est le modèle utilisé par la plateforme.</p>
      </Panneau>

      <div className="grille-2">
        <Panneau titre="PR-AUC de chaque expérience" sousTitre="Plus c'est long, mieux c'est (1 = parfait)">
          <BarresHorizontales max={1} format={(v) => dec(v, 3)} titreLignes="Expérience" titreValeurs="PR-AUC (0 à 1)"
            elements={e.map((x) => ({ label: x.code + " · " + x.famille, valeur: x.pr_auc,
                                      couleur: x.retenu ? "#C9A24B" : x.famille === "Complet" ? "#CBD3E3" : "#2E5BFF" }))} />
          <Lecture>plus la barre est longue, mieux le modèle repère les fraudes. En doré : le modèle utilisé par la plateforme.
            En gris : les essais avec les soldes, trop beaux pour être réalistes.</Lecture>
        </Panneau>
        <Panneau titre="Ce qu'apportent le temps et le graphe" sousTitre="Gain de PR-AUC par rapport à R0 (type + montant)">
          <BarresHorizontales max={1} format={(v) => `+${dec(v, 3)}`} titreLignes="Information ajoutée" titreValeurs="Gain de PR-AUC"
            elements={apports.map((x) => ({ label: x.ajout, valeur: x.gain_pr_auc, couleur: x.ajout === "Graphe" ? "#6D4AFF" : "#E08A00" }))} />
          <Lecture>chaque barre montre combien le modèle s'améliore quand on lui donne cette information en plus du type et du
            montant. Le temps apporte le plus : c'est l'enchaînement des opérations qui trahit la fraude.</Lecture>
        </Panneau>
      </div>
    </>
  );
}

// ---------------------------------------------------------------------------
function ModeleFinal({ f }) {
  const r = f.resultats_test;
  return (
    <>
      <div className="grille-kpi">
        <Carte titre="Algorithme" valeur="XGBoost" sousTitre="400 arbres de décision" couleur="sombre" />
        <Carte titre="PR-AUC (test)" valeur={dec(r.pr_auc, 3)} sousTitre={`ROC-AUC ${dec(r.roc_auc, 3)}`} />
        <Carte titre="Rappel" valeur={pct(r.rappel)} sousTitre={`${nb(r.fraudes_detectees)} fraudes détectées sur ${nb(r.fraudes_detectees + r.fraudes_manquees)}`} couleur="vert" />
        <Carte titre="Précision" valeur={pct(r.precision)} sousTitre={`${nb(r.fausses_alertes)} fausses alertes`} couleur="orange" />
      </div>
      <div className="grille-2">
        <Panneau titre="Les 13 variables du modèle" sousTitre={f.variables_calcul}>
          <table className="tableau">
            <thead><tr><th>Variable</th><th>Groupe</th><th>Signification</th></tr></thead>
            <tbody>{f.variables.map((v) => (
              <tr key={v.nom}><td><code>{v.nom}</code></td><td><span className={`groupe ${v.groupe}`}>{v.groupe}</span></td><td className="petit">{v.description}</td></tr>))}</tbody>
          </table>
        </Panneau>
        <div className="colonne">
          <Panneau titre="Hyperparamètres" sousTitre="Réglages de XGBoost">
            <table className="tableau"><tbody>{f.hyperparametres.map((h) => (
              <tr key={h.nom}><td>{h.nom}</td><td className="droite"><strong className="num">{h.valeur}</strong></td></tr>))}</tbody></table>
            <p className="aide">{f.hyperparametres_note}</p>
          </Panneau>
          <Panneau titre="Matrice de confusion (test, seuil d'alerte)">
            <div className="confusion">
              <div className="entete" /><div className="entete">Prédit normale</div><div className="entete">Prédit suspecte</div>
              <div className="entete">Vraie normale</div>
              <div className="case vn"><strong>{nb(f.confusion.vraies_normales)}</strong>bien classées</div>
              <div className="case fp"><strong>{nb(f.confusion.fausses_alertes)}</strong>fausses alertes</div>
              <div className="entete">Vraie fraude</div>
              <div className="case fn"><strong>{nb(f.confusion.fraudes_manquees)}</strong>fraudes manquées</div>
              <div className="case vp"><strong>{nb(f.confusion.fraudes_detectees)}</strong>fraudes détectées</div>
            </div>
            <Lecture>les lignes donnent la réalité, les colonnes la décision du modèle. En vert : les bonnes décisions.
              En orange : les fausses alertes (vérifiées par l'analyste). En rouge : les fraudes qui passent.</Lecture>
          </Panneau>
        </div>
      </div>
      <div className="grille-2">
        <Panneau titre="Trois niveaux de risque" sousTitre={f.alertes_test}>
          <table className="tableau">
            <thead><tr><th>Niveau</th><th className="droite">Normales</th><th className="droite">Fraudes</th><th className="droite">Taux de fraude</th><th className="droite">Part des fraudes</th></tr></thead>
            <tbody>{f.niveaux.map((n) => (
              <tr key={n.niveau}><td><Badge valeur={n.niveau} /></td><td className="droite">{nb(n.normales)}</td><td className="droite">{nb(n.fraudes)}</td>
                <td className="droite">{n.taux_fraude_pct.toLocaleString("fr-FR")} %</td><td className="droite">{n.part_fraudes_pct.toLocaleString("fr-FR")} %</td></tr>))}</tbody>
          </table>
          <ul className="liste-simple" style={{ marginTop: 12 }}>
            <li><strong>Seuil d'alerte {dec(f.seuils.alerte)} : </strong>{f.seuils.regle_alerte}</li>
            <li><strong>Seuil élevé {dec(f.seuils.eleve)} : </strong>{f.seuils.regle_eleve}</li>
          </ul>
          <p className="aide">{f.seuils.note_score}</p>
        </Panneau>
        <Panneau titre="Analyse des erreurs" sousTitre="Où le modèle se trompe-t-il ?">
          <ul className="liste-simple">{f.erreurs.map((x) => <li key={x}>{x}</li>)}</ul>
        </Panneau>
      </div>
    </>
  );
}

// ---------------------------------------------------------------------------
function Explicabilite({ x }) {
  return (
    <>
      <div className="grille-2">
        <Panneau titre="Comment le modèle explique ses décisions">
          <div className="note">{x.methode}</div>
          <h4>Variables les plus importantes</h4>
          <ol className="liste-simple">{x.importance_r3.map((v) => <li key={v}><code>{v}</code></li>)}</ol>
        </Panneau>
        <Panneau titre="Part de l'explication par groupe de variables" sousTitre="Moyenne des contributions SHAP sur les alertes du test">
          <BarresHorizontales max={100} format={(v) => `${v.toLocaleString("fr-FR")} %`} titreLignes="Groupe de variables" titreValeurs="Part de l'explication"
            elements={x.groupes.map((g) => ({ label: g.groupe, valeur: g.part_pct, couleur: COULEUR_GROUPE[g.groupe] }))} />
          <Lecture>la longueur de chaque barre indique quelle part des décisions du modèle s'explique par ce groupe d'informations.</Lecture>
          <div className="note or" style={{ marginTop: 10 }}>{x.lecture}</div>
        </Panneau>
      </div>
      <Panneau titre="Trois alertes expliquées" sousTitre="Ce que voit l'analyste : les motifs qui poussent vers « suspect »">
        <div className="grille-3">
          {x.exemples.map((e) => (
            <div key={e.id_transaction} className="candidat">
              <h5><span>Transaction <span className="num">{e.id_transaction}</span></span><Badge valeur={e.niveau} /></h5>
              <p className="petit">{e.type} · {e.montant.toLocaleString("fr-FR", { minimumFractionDigits: 2 })} DH · score {e.score.toFixed(3).replace(".", ",")}</p>
              <p><strong>Réalité : </strong><span className={`badge ${e.realite === "Fraude" ? "rouge" : "vert"}`}>{e.realite}</span></p>
              <BarresPourcentage elements={e.motifs} />
              <Lecture>chaque ligne est une raison ; la barre donne son poids dans la décision.</Lecture>
            </div>
          ))}
        </div>
      </Panneau>
    </>
  );
}

// ---------------------------------------------------------------------------
function AssistantIA({ a }) {
  return (
    <>
      <div className="grille-kpi">
        <Carte titre="Type" valeur="Agent LLM" sousTitre={a.type} couleur="sombre" />
        <Carte titre="Modèle de langage" valeur={a.modele} sousTitre={`Secours : ${a.modeles_secours.join(", ") || "aucun"}`} />
        <Carte titre="Outils disponibles" valeur={nb(a.outils.length)} sousTitre="exécutés par la plateforme" couleur="violet" />
        <Carte titre="Appels d'outils" valeur={`≤ ${a.max_appels_outils}`} sousTitre="par question" couleur="orange" />
      </div>
      <Panneau titre="Structure de l'agent" sousTitre={a.fournisseur}>
        <div className="flux-agent">{a.principe.map((p) => <div key={p.etape}><strong>{p.etape}</strong>{p.texte}</div>)}</div>
      </Panneau>
      <div className="grille-large">
        <Panneau titre="Outils mis à la disposition du LLM" sousTitre="Le LLM ne voit jamais la base : il demande un outil">
          <table className="tableau">
            <thead><tr><th>Outil</th><th>Rôle</th><th>Paramètres</th></tr></thead>
            <tbody>{a.outils.map((o) => (
              <tr key={o.nom}><td><code>{o.nom}</code></td><td className="petit">{o.description}</td>
                <td className="petit">{o.parametres.length ? o.parametres.join(", ") : "—"}</td></tr>))}</tbody>
          </table>
        </Panneau>
        <Panneau titre="Règles de sécurité">
          <ul className="liste-simple">{a.securite.map((s) => <li key={s}>{s}</li>)}</ul>
        </Panneau>
      </div>
    </>
  );
}

// ---------------------------------------------------------------------------
function SeuilsEvaluation({ f, surChangement }) {
  const { notifier } = useApp();
  const params = useDonnees(() => api("/api/parametres"), []);
  const ev = useDonnees(() => api("/api/statistiques/evaluation"), []);
  const [valeurs, setValeurs] = useState({});
  const enregistrer = async (cle) => {
    try {
      await api(`/api/parametres/${cle}`, { methode: "PUT", corps: { valeur: String(valeurs[cle]) } });
      notifier(`Seuil « ${cle} » enregistré : il s'applique aux prochaines heures analysées.`, "succes");
      params.recharger(); surChangement();
    } catch (e) { notifier(e.message, "danger"); }
  };
  const e = ev.donnees;
  return (
    <div className="grille-2">
      <Panneau titre="Seuils de risque utilisés par la plateforme" sousTitre="Modifiables uniquement par l'Expert technique">
        {!params.donnees ? <Chargement /> : (
          <table className="tableau"><thead><tr><th>Seuil</th><th>Valeur d'origine</th><th>Valeur actuelle</th><th /></tr></thead>
            <tbody>{["seuil_alerte", "seuil_eleve"].map((cle) => {
              const p = params.donnees[cle];
              return (
                <tr key={cle}><td><strong>{cle === "seuil_alerte" ? "Alerte (faible → modéré)" : "Élevé (modéré → élevé)"}</strong><div className="petit">{p.description}</div></td>
                  <td className="num">{dec(cle === "seuil_alerte" ? f.seuils.alerte : f.seuils.eleve)}</td>
                  <td><input style={{ width: 100 }} value={valeurs[cle] ?? p.valeur} onChange={(ev2) => setValeurs({ ...valeurs, [cle]: ev2.target.value })} /></td>
                  <td><button disabled={valeurs[cle] === undefined || valeurs[cle] === p.valeur} onClick={() => enregistrer(cle)}>Enregistrer</button></td></tr>
              );
            })}</tbody></table>
        )}
        <p className="aide">Baisser le seuil d'alerte détecte plus de fraudes mais crée plus de fausses alertes ; le monter fait l'inverse.
          Les alertes déjà créées ne changent pas.</p>
      </Panneau>
      <Panneau titre="Évaluation en direct" sousTitre="Transactions déjà analysées par la plateforme, comparées aux étiquettes PaySim">
        {!e ? (ev.erreur ? <Erreur message={ev.erreur} /> : <Chargement />) : (
          <>
            <div className="grille-2">
              <Carte titre="Fraudes réelles" valeur={nb(e.fraudes_reelles)} />
              <Carte titre="Fraudes détectées" valeur={nb(e.fraudes_detectees)} sousTitre={`Rappel : ${e.rappel_pct ?? "—"} %`} couleur="vert" />
              <Carte titre="Fraudes manquées" valeur={nb(e.fraudes_manquees)} couleur="rouge" />
              <Carte titre="Fausses alertes" valeur={nb(e.fausses_alertes)} sousTitre={`Précision : ${e.precision_pct ?? "—"} %`} couleur="orange" />
            </div>
            {Object.keys(e.decisions_des_analystes).length > 0 && (
              <table className="tableau" style={{ marginTop: 12 }}><thead><tr><th>Décision de l'analyste / réalité</th><th className="droite">Nombre</th></tr></thead>
                <tbody>{Object.entries(e.decisions_des_analystes).map(([k, v]) => <tr key={k}><td>{k}</td><td className="droite">{nb(v)}</td></tr>)}</tbody></table>
            )}
            <p className="aide">Les étiquettes de PaySim servent uniquement à évaluer ; elles ne sont jamais utilisées pour décider.</p>
          </>
        )}
      </Panneau>
    </div>
  );
}
