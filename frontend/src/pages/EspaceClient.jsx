// EspaceClient.jsx – Espace du client (profil Client) : ses opérations signalées et sa réponse.
// Le client répond « C'est bien moi » ou « Ce n'est pas moi ». Sa réponse est transmise en temps
// réel à l'analyste, qui garde la décision finale (le statut de l'alerte ne change pas tout seul).
import { useEffect, useState } from "react";
import { api, date, montant, nb } from "../api";
import { useApp } from "../App";
import { Chargement, Erreur, Vide, useDonnees } from "../composants/Elements";

export default function EspaceClient() {
  const { reponsesClients, notifier } = useApp();
  const ops = useDonnees(() => api("/api/client/operations"), []);
  useEffect(() => { if (reponsesClients) ops.recharger(); /* nouvelle opération à vérifier */
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reponsesClients]);

  if (ops.chargement && !ops.donnees) return <Chargement />;
  if (ops.erreur) return <Erreur message={ops.erreur} />;
  const { compte, operations } = ops.donnees;
  const aTraiter = operations.filter((o) => !o.reponse).length;

  return (
    <>
      <section className="bandeau-client">
        <div>
          <h1>Bonjour{compte.nom_client ? `, ${compte.nom_client}` : ""}</h1>
          <p>Compte <span className="num">{compte.id_compte}</span></p>
        </div>
        <div style={{ textAlign: "right" }}>
          <div className="num" style={{ fontSize: 30, fontWeight: 800 }}>{nb(aTraiter)}</div>
          <p style={{ margin: 0 }}>opération(s) à vérifier</p>
        </div>
      </section>
      <div className="note or">
        Notre système a repéré des opérations <strong>inhabituelles</strong> sur votre compte. Cela ne veut pas dire qu'il
        y a une fraude : merci de nous dire si vous en êtes bien l'auteur. Votre réponse est transmise immédiatement
        à un conseiller.
      </div>
      {operations.length === 0
        ? <Vide texte="Aucune opération à vérifier pour le moment. Vous serez prévenu ici si une opération paraît inhabituelle." />
        : operations.map((o) => <Operation key={o.id} o={o} surReponse={() => { ops.recharger(); notifier("Merci, votre réponse a été transmise à un conseiller.", "succes"); }} />)}
    </>
  );
}

function Operation({ o, surReponse }) {
  const [commentaire, setCommentaire] = useState("");
  const [envoi, setEnvoi] = useState(false);
  const [erreur, setErreur] = useState(null);
  const repondre = async (reponse) => {
    setEnvoi(true); setErreur(null);
    try { await api(`/api/client/alertes/${o.id}/reponse`, { methode: "POST", corps: { reponse, commentaire } }); surReponse(); }
    catch (e) { setErreur(e.message); } finally { setEnvoi(false); }
  };
  return (
    <article className={`operation ${o.reponse ? "" : "a-traiter"}`}>
      <div>
        <h3>{o.type === "TRANSFER" ? "Virement" : o.type === "CASH_OUT" ? "Retrait" : o.type}
          <span className="badge gris">{o.type}</span>
          {o.reponse
            ? <span className={`badge ${o.reponse === "Contestée" ? "rouge" : "vert"}`}>{o.reponse === "Contestée" ? "Vous avez contesté" : "Vous avez confirmé"}</span>
            : <span className="badge or">À vérifier</span>}
        </h3>
        <div className="montant-client">{montant(o.montant)}</div>
        <p>Le {date(o.date_heure)} · vers le compte <span className="num">{o.compte_destinataire}</span></p>
        <p>Solde de votre compte : {montant(o.solde_avant_emetteur)} → <strong>{montant(o.solde_apres_emetteur)}</strong></p>
        {o.reponse && <p>Réponse envoyée le {date(o.date_reponse)}{o.commentaire_client ? ` – « ${o.commentaire_client} »` : ""}. Un conseiller traite votre dossier.</p>}
        {!o.reponse && (
          <input style={{ marginTop: 10, width: "100%", maxWidth: 460 }} placeholder="Commentaire (facultatif)"
                 value={commentaire} onChange={(e) => setCommentaire(e.target.value)} />
        )}
        <Erreur message={erreur} />
      </div>
      {!o.reponse && (
        <div className="choix">
          <button className="succes" disabled={envoi} onClick={() => repondre("Reconnue")}>✓ C'est bien moi</button>
          <button className="danger" disabled={envoi} onClick={() => repondre("Contestée")}>✕ Ce n'est pas moi</button>
        </div>
      )}
    </article>
  );
}
