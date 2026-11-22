// Assistant.jsx – Assistant conversationnel (cahier des charges §9).
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useApp } from "../App";
import { Markdown } from "../composants/Elements";

const SUGGESTIONS = [
  "Pourquoi l'alerte la plus récente à risque élevé est-elle suspecte ?",
  "Quelles opérations inhabituelles pour le compte C1079679103 ?",
  "Fais une synthèse des alertes à risque élevé du 17 janvier.",
  "Comment évoluent les transactions suspectes selon l'heure de la journée ?",
];

// « alerte 10925 » -> lien vers l'alerte, « transaction 5770038 » -> détail, « compte C123 » -> graphe
function lienReference(ref) {
  const [type, id] = ref.split(" ");
  if (type === "alerte") return `#/alertes/${id}`;
  if (type === "transaction") return `#/transactions/${id}`;
  if (type === "compte") return `#/graphe/${id}`;
  return null;
}

export default function Assistant() {
  const { conversation, setConversation } = useApp();
  const [question, setQuestion] = useState("");
  const [attente, setAttente] = useState(false);
  const fin = useRef();
  useEffect(() => { fin.current?.scrollIntoView({ behavior: "smooth" }); }, [conversation, attente]);

  const envoyer = async (texte) => {
    const q = (texte ?? question).trim();
    if (!q || attente) return;
    const historique = conversation.flatMap((m) => [{ role: "user", content: m.question }, ...(m.reponse ? [{ role: "assistant", content: m.reponse }] : [])]);
    setConversation((c) => [...c, { question: q }]);
    setQuestion(""); setAttente(true);
    try {
      const r = await api("/api/assistant", { methode: "POST", corps: { question: q, historique } });
      setConversation((c) => c.map((m, i) => (i === c.length - 1 ? { ...m, ...r } : m)));
    } catch (e) {
      setConversation((c) => c.map((m, i) => (i === c.length - 1 ? { ...m, erreur: e.message } : m)));
    } finally { setAttente(false); }
  };

  return (
    <div className="page assistant">
      <div className="titre-page"><h1>Assistant d'analyse</h1>
        {conversation.length > 0 && <button onClick={() => setConversation([])}>Nouvelle conversation</button>}</div>
      <p className="aide">L'assistant répond uniquement à partir des données de la plateforme, cite ses références et ne confirme
        jamais une fraude : la décision appartient à l'analyste.</p>
      <div className="discussion">
        {conversation.length === 0 && (
          <div className="suggestions">{SUGGESTIONS.map((s) => <button key={s} onClick={() => envoyer(s)}>{s}</button>)}</div>
        )}
        {conversation.map((m, i) => (
          <div key={i}>
            <div className="bulle utilisateur">{m.question}</div>
            {m.reponse && (
              <div className="bulle assistant-bulle">
                <Markdown texte={m.reponse} />
                {m.references?.length > 0 && (
                  <div className="references">Références : {m.references.map((r) => {
                    const lien = lienReference(r);
                    return lien ? <a key={r} href={lien}>{r}</a> : <span key={r}>{r}</span>;
                  })}</div>
                )}
                <small className="meta">{m.outils_utilises?.length ? `Données consultées : ${m.outils_utilises.map((o) => o.outil).join(", ")}` : "Aucune donnée consultée"}
                  {m.modele && ` · ${m.modele}`}</small>
              </div>
            )}
            {m.erreur && <div className="bulle erreur">{m.erreur}</div>}
          </div>
        ))}
        {attente && <div className="bulle assistant-bulle"><span className="rond" /> L'assistant consulte les données…</div>}
        <div ref={fin} />
      </div>
      <form className="saisie" onSubmit={(e) => { e.preventDefault(); envoyer(); }}>
        <input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Poser une question sur les alertes, transactions ou comptes…" />
        <button className="principal" disabled={attente || !question.trim()}>Envoyer</button>
      </form>
    </div>
  );
}
