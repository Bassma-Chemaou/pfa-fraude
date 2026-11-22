// Elements.jsx – Petits composants d'affichage réutilisés dans toutes les pages.
import { useEffect, useMemo, useRef, useState } from "react";
import { marked } from "marked";
import DOMPurify from "dompurify";

export function Badge({ valeur, type = "niveau" }) {
  if (!valeur) return <span className="badge">—</span>;
  const classe = type === "niveau"
    ? { "Élevé": "rouge", "Modéré": "orange", "Faible": "vert" }[valeur]
    : { "Nouvelle": "bleu", "En cours d'analyse": "orange", "Confirmée": "rouge", "Rejetée": "vert",
        "Clôturée": "gris", "Envoyé": "gris", "Reçu": "bleu", "Pris en charge": "vert", "Suspecte": "orange",
        "Normale": "vert", "Accepté": "vert", "Refusé": "rouge" }[valeur];
  return <span className={`badge ${classe || ""}`}>{valeur}</span>;
}

export function Carte({ titre, valeur, sousTitre, couleur, icone }) {
  return (
    <div className={`carte-kpi ${couleur || ""}`}>
      {icone && <div className="kpi-icone">{icone}</div>}
      <div>
        <div className="kpi-titre">{titre}</div>
        <div className="kpi-valeur">{valeur}</div>
        {sousTitre && <div className="kpi-sous-titre">{sousTitre}</div>}
      </div>
    </div>
  );
}

export function Panneau({ titre, actions, children, className = "" }) {
  return (
    <section className={`panneau ${className}`}>
      {(titre || actions) && (
        <header className="panneau-entete">
          <h3>{titre}</h3>
          <div className="panneau-actions">{actions}</div>
        </header>
      )}
      <div className="panneau-corps">{children}</div>
    </section>
  );
}

export function Chargement({ texte = "Chargement…" }) {
  return <div className="chargement"><span className="rond" /> {texte}</div>;
}

export function Erreur({ message }) {
  return message ? <div className="message erreur">{message}</div> : null;
}

export function Vide({ texte }) {
  return <div className="vide">{texte}</div>;
}

// Jauge du score de risque (demi-cercle)
export function Jauge({ valeur = 0, niveau }) {
  const couleur = { "Élevé": "#dc2626", "Modéré": "#ea580c", "Faible": "#16a34a" }[niveau] || "#64748b";
  const angle = Math.PI * (1 - Math.min(Math.max(valeur, 0), 1));
  const x = 100 + 80 * Math.cos(angle), y = 100 - 80 * Math.sin(angle);
  return (
    <svg viewBox="0 0 200 120" className="jauge" role="img" aria-label={`Score ${valeur}`}>
      <path d="M20 100 A80 80 0 0 1 180 100" fill="none" stroke="#e5e7eb" strokeWidth="16" strokeLinecap="round" />
      {valeur > 0.001 && (
        <path d={`M20 100 A80 80 0 0 1 ${x.toFixed(1)} ${y.toFixed(1)}`} fill="none" stroke={couleur}
              strokeWidth="16" strokeLinecap="round" />
      )}
      <text x="100" y="88" textAnchor="middle" className="jauge-valeur">{valeur.toFixed(3).replace(".", ",")}</text>
      <text x="100" y="112" textAnchor="middle" className="jauge-legende">indicateur de risque</text>
    </svg>
  );
}

// Texte Markdown sécurisé (réponses de l'assistant)
export function Markdown({ texte }) {
  const html = useMemo(() => DOMPurify.sanitize(marked.parse(texte || "")), [texte]);
  return <div className="markdown" dangerouslySetInnerHTML={{ __html: html }} />;
}

export function Pagination({ page, taille, total, surChangement }) {
  const pages = Math.max(1, Math.ceil(total / taille));
  return (
    <div className="pagination">
      <span>{total.toLocaleString("fr-FR")} résultat(s)</span>
      <button disabled={page <= 1} onClick={() => surChangement(page - 1)}>‹ Précédent</button>
      <span>Page {page} / {pages}</span>
      <button disabled={page >= pages} onClick={() => surChangement(page + 1)}>Suivant ›</button>
    </div>
  );
}

export function Fenetre({ titre, children, surFermeture, large }) {
  const ref = useRef();
  useEffect(() => {
    const echap = (e) => e.key === "Escape" && surFermeture();
    window.addEventListener("keydown", echap);
    return () => window.removeEventListener("keydown", echap);
  }, [surFermeture]);
  return (
    <div className="voile" onMouseDown={(e) => e.target === e.currentTarget && surFermeture()}>
      <div className={`fenetre ${large ? "large" : ""}`} ref={ref} role="dialog" aria-label={titre}>
        <header><h3>{titre}</h3><button className="fermer" onClick={surFermeture} aria-label="Fermer">×</button></header>
        <div className="fenetre-corps">{children}</div>
      </div>
    </div>
  );
}

// Charge des données au montage et quand les dépendances changent
export function useDonnees(charger, dependances) {
  const [etat, setEtat] = useState({ donnees: null, erreur: null, chargement: true });
  const [version, setVersion] = useState(0);
  useEffect(() => {
    let actif = true;
    setEtat((e) => ({ ...e, chargement: true, erreur: null }));
    charger()
      .then((donnees) => actif && setEtat({ donnees, erreur: null, chargement: false }))
      .catch((e) => actif && setEtat({ donnees: null, erreur: e.message, chargement: false }));
    return () => { actif = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...dependances, version]);
  return { ...etat, recharger: () => setVersion((v) => v + 1) };
}
