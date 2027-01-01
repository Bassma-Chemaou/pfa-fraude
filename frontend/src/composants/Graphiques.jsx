// Graphiques.jsx – Graphiques simples en SVG (courbes et barres), sans bibliothèque externe.
import { useEffect, useRef, useState } from "react";

const LARGEUR = 640;

function graduations(max, n = 4) {
  if (max <= 0) return [0];
  const pas = Math.pow(10, Math.floor(Math.log10(max / n)));
  const multiple = [1, 2, 5, 10].find((m) => (max / (pas * m)) <= n) || 10;
  const unite = pas * multiple;
  return Array.from({ length: Math.floor(max / unite) + 2 }, (_, i) => i * unite).filter((v) => v <= max);
}
const fr = (v, d = 0) => v.toLocaleString("fr-FR", { maximumFractionDigits: d });
export const court = (v) => (v >= 1e9 ? `${fr(v / 1e9, 1)} Md` : v >= 1e6 ? `${fr(v / 1e6, 1)} M` : v >= 1e3 ? `${fr(v / 1e3)} k` : fr(v, 2));

// series : [{ nom, couleur, valeurs: [..], axe: "gauche" | "droite" }] ; etiquettes : [..]
export function Courbes({ series, etiquettes, hauteur = 220, titreX, titreY }) {
  if (!etiquettes?.length) return <div className="vide">Aucune donnée</div>;
  const m = { g: titreY ? 64 : 48, d: 48, h: 12, b: titreX ? 44 : 28 };
  const L = LARGEUR - m.g - m.d, H = hauteur - m.h - m.b;
  const maxAxe = (axe) => Math.max(1e-9, ...series.filter((s) => (s.axe || "gauche") === axe).flatMap((s) => s.valeurs));
  const max = { gauche: maxAxe("gauche"), droite: maxAxe("droite") };
  const x = (i) => m.g + (etiquettes.length === 1 ? L / 2 : (i * L) / (etiquettes.length - 1));
  const y = (v, axe) => m.h + H - (v / (max[axe] * 1.1)) * H;
  const pasEtiquette = Math.ceil(etiquettes.length / 8);
  return (
    <div>
      <svg viewBox={`0 0 ${LARGEUR} ${hauteur}`} className="graphique">
        {graduations(max.gauche * 1.1).map((g) => (
          <g key={g}>
            <line x1={m.g} x2={LARGEUR - m.d} y1={y(g, "gauche")} y2={y(g, "gauche")} className="grille" />
            <text x={m.g - 6} y={y(g, "gauche") + 4} textAnchor="end" className="axe">{court(g)}</text>
          </g>
        ))}
        {series.some((s) => s.axe === "droite") && graduations(max.droite * 1.1).map((g) => (
          <text key={g} x={LARGEUR - m.d + 6} y={y(g, "droite") + 4} className="axe">{court(g)}</text>
        ))}
        {etiquettes.map((e, i) => i % pasEtiquette === 0 && (
          <text key={i} x={x(i)} y={m.h + H + 16} textAnchor="middle" className="axe">{e}</text>
        ))}
        <TitresAxes largeur={LARGEUR} hauteur={hauteur} m={m} titreX={titreX} titreY={titreY} />
        {series.map((s) => (
          <polyline key={s.nom} fill="none" stroke={s.couleur} strokeWidth="2.2" strokeLinejoin="round"
                    points={s.valeurs.map((v, i) => `${x(i)},${y(v, s.axe || "gauche")}`).join(" ")} />
        ))}
      </svg>
      <div className="legende">
        {series.map((s) => <span key={s.nom}><i style={{ background: s.couleur }} />{s.nom}{s.axe === "droite" ? " (axe droit)" : ""}</span>)}
      </div>
    </div>
  );
}

// donnees : [{ label, valeur, couleur }]
export function Barres({ donnees, hauteur = 220, format = (v) => fr(v, 2), titreX, titreY }) {
  if (!donnees?.length) return <div className="vide">Aucune donnée</div>;
  const m = { g: titreY ? 64 : 48, d: 12, h: 18, b: titreX ? 44 : 28 };
  const L = LARGEUR - m.g - m.d, H = hauteur - m.h - m.b;
  const max = Math.max(1e-9, ...donnees.map((d) => d.valeur));
  const pas = L / donnees.length, largeur = Math.min(48, pas * 0.7);
  const y = (v) => m.h + H - (v / (max * 1.1)) * H;
  return (
    <svg viewBox={`0 0 ${LARGEUR} ${hauteur}`} className="graphique">
      {graduations(max * 1.1).map((g) => (
        <g key={g}>
          <line x1={m.g} x2={LARGEUR - m.d} y1={y(g)} y2={y(g)} className="grille" />
          <text x={m.g - 6} y={y(g) + 4} textAnchor="end" className="axe">{court(g)}</text>
        </g>
      ))}
      <TitresAxes largeur={LARGEUR} hauteur={hauteur} m={m} titreX={titreX} titreY={titreY} />
      {donnees.map((d, i) => {
        const cx = m.g + pas * i + pas / 2;
        return (
          <g key={d.label}>
            <rect x={cx - largeur / 2} y={y(d.valeur)} width={largeur} height={Math.max(0, m.h + H - y(d.valeur))}
                  rx="3" fill={d.couleur || "#2E5BFF"}><title>{`${d.label} : ${format(d.valeur)}`}</title></rect>
            <text x={cx} y={m.h + H + 16} textAnchor="middle" className="axe">{d.label}</text>
            {donnees.length <= 8 && <text x={cx} y={y(d.valeur) - 5} textAnchor="middle" className="valeur-barre">{format(d.valeur)}</text>}
          </g>
        );
      })}
    </svg>
  );
}

// Barres horizontales de pourcentages (motifs de signalement)
export function BarresPourcentage({ elements }) {
  return (
    <ul className="barres-pct">
      {elements.map((e, i) => (
        <li key={i}>
          <div className="barres-pct-texte">
            <span className={`groupe ${e.groupe}`}>{e.groupe}</span> {e.texte}
          </div>
          {e.poids_pct != null && (
            <div className="barres-pct-ligne">
              <div className="barres-pct-remplissage" style={{ width: `${Math.max(e.poids_pct, 1)}%` }} />
              <span>{e.poids_pct.toLocaleString("fr-FR")} %</span>
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}


// ---------------------------------------------------------------------------
// Courbe temporelle unique (analyse temporelle, tableau de bord)
// points : [{ etiquette, valeur, suspectes, details: [lignes de l'infobulle] }]
// Une aire bleue pour la valeur, un point rouge sur chaque période (ou opération) suspecte.
// escalier = true : le solde reste constant entre deux opérations (courbe en marches).
// ---------------------------------------------------------------------------
export function CourbeTemporelle({ points, hauteur = 260, couleur = "#2E5BFF", escalier = false,
                                   formatValeur = court, nomValeur = "Valeur", titreX, titreY }) {
  const zone = useRef(null);
  const [survol, setSurvol] = useState(null);
  // La largeur du dessin suit celle du cadre : les textes gardent leur vraie taille (demi-colonne ou pleine page)
  const [LARGE, setLarge] = useState(900);
  useEffect(() => {
    if (!zone.current || typeof ResizeObserver === "undefined") return;
    const o = new ResizeObserver(([e]) => setLarge(Math.max(360, Math.round(e.contentRect.width))));
    o.observe(zone.current);
    return () => o.disconnect();
  }, [points?.length > 0]);       // le cadre n'existe qu'une fois qu'il y a des données
  if (!points?.length) return <div className="vide">Aucune donnée pour ces filtres.</div>;
  const m = { g: titreY ? 74 : 56, d: 16, h: 18, b: titreX ? 46 : 30 };
  const L = LARGE - m.g - m.d, H = hauteur - m.h - m.b;
  const max = Math.max(1e-9, ...points.map((p) => p.valeur || 0));
  const x = (i) => m.g + (points.length === 1 ? L / 2 : (i * L) / (points.length - 1));
  const y = (v) => m.h + H - ((v || 0) / (max * 1.1)) * H;
  let trace = `M${x(0)},${y(points[0].valeur)}`;
  for (let i = 1; i < points.length; i++) {
    trace += escalier ? ` H${x(i)} V${y(points[i].valeur)}` : ` L${x(i)},${y(points[i].valeur)}`;
  }
  const aire = `${trace} L${x(points.length - 1)},${m.h + H} L${x(0)},${m.h + H} Z`;
  const pasEtiquette = Math.ceil(points.length / Math.max(3, Math.floor(LARGE / 120)));   // une date tous les ~120 px
  const maxSusp = Math.max(1, ...points.map((p) => p.suspectes || 0));
  const bouger = (e) => {
    const r = zone.current.getBoundingClientRect();
    const xs = ((e.clientX - r.left) / r.width) * LARGE;
    const i = Math.round(((xs - m.g) / L) * (points.length - 1));
    setSurvol(Math.min(points.length - 1, Math.max(0, i)));
  };
  const p = survol !== null ? points[survol] : null;
  return (
    <div className="zone-courbe" ref={zone} onMouseMove={bouger} onMouseLeave={() => setSurvol(null)}>
      <svg viewBox={`0 0 ${LARGE} ${hauteur}`} className="graphique" role="img" aria-label={nomValeur}>
        <defs>
          <linearGradient id="degradeCourbe" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0" stopColor={couleur} stopOpacity=".22" /><stop offset="1" stopColor={couleur} stopOpacity="0" />
          </linearGradient>
        </defs>
        {graduations(max * 1.1).map((g) => (
          <g key={g}>
            <line x1={m.g} x2={LARGE - m.d} y1={y(g)} y2={y(g)} className="grille" />
            <text x={m.g - 8} y={y(g) + 4} textAnchor="end" className="axe">{formatValeur(g)}</text>
          </g>
        ))}
        {points.map((pt, i) => i % pasEtiquette === 0 && (
          <text key={i} x={x(i)} y={m.h + H + 16} textAnchor="middle" className="axe">{pt.etiquette}</text>
        ))}
        <TitresAxes largeur={LARGE} hauteur={hauteur} m={m} titreX={titreX} titreY={titreY} />
        <path d={aire} fill="url(#degradeCourbe)" />
        <path d={trace} fill="none" stroke={couleur} strokeWidth="2.5" strokeLinejoin="round" />
        {p && <line x1={x(survol)} x2={x(survol)} y1={m.h} y2={m.h + H} stroke="#0A1430" strokeOpacity=".25" strokeDasharray="3 3" />}
        {points.map((pt, i) => pt.suspectes > 0 && (
          <circle key={i} cx={x(i)} cy={y(pt.valeur)} r={4 + 4 * Math.sqrt(pt.suspectes / maxSusp)}
                  fill="#D92D3A" stroke="#fff" strokeWidth="2" />
        ))}
        {p && <circle cx={x(survol)} cy={y(p.valeur)} r="5" fill="#fff" stroke={couleur} strokeWidth="2.5" />}
      </svg>
      {p && (
        <div className="infobulle" style={{ left: `${(x(survol) / LARGE) * 100}%`, top: `${(y(p.valeur) / hauteur) * 100}%` }}>
          <div>{p.titre || p.etiquette}</div>
          <div>{nomValeur} : <strong>{p.valeurTexte ?? formatValeur(p.valeur)}</strong></div>
          {(p.details || []).map((d, i) => <div key={i} className={d.rouge ? "rouge" : ""}>{d.texte ?? d}</div>)}
        </div>
      )}
      <div className="legende">
        <span><i style={{ background: couleur }} />{nomValeur}</span>
        <span><i style={{ background: "#D92D3A" }} />Opération suspecte (taille = nombre)</span>
      </div>
    </div>
  );
}

// Barres horizontales simples (comparaison de modèles, parts SHAP)
export function BarresHorizontales({ elements, max, format = (v) => v, titreLignes, titreValeurs }) {
  const plafond = max ?? Math.max(1e-9, ...elements.map((e) => e.valeur));
  return (
    <div>
      {(titreLignes || titreValeurs) && (
        <div className="barre-h entete-axes"><span>{titreLignes}</span><span>{titreValeurs} →</span><span /></div>
      )}
      {elements.map((e) => (
        <div key={e.label} className="barre-h">
          <span>{e.label}</span>
          <span className="piste"><i style={{ width: `${Math.max(1, (e.valeur / plafond) * 100)}%`, background: e.couleur }} /></span>
          <span className="valeur">{format(e.valeur)}</span>
        </div>
      ))}
    </div>
  );
}


// Noms des axes (pour qu'un lecteur non technique sache ce que montre chaque axe)
function TitresAxes({ largeur, hauteur, m, titreX, titreY }) {
  const H = hauteur - m.h - m.b;
  return (
    <>
      {titreX && <text x={m.g + (largeur - m.g - m.d) / 2} y={hauteur - 4} textAnchor="middle" className="titre-axe">{titreX}</text>}
      {titreY && <text transform={`translate(12 ${m.h + H / 2}) rotate(-90)`} textAnchor="middle" className="titre-axe">{titreY}</text>}
    </>
  );
}

// Une ou deux phrases sous un graphique : comment le lire
export function Lecture({ children }) {
  return <p className="lecture-graphe"><strong>Comment lire : </strong>{children}</p>;
}
