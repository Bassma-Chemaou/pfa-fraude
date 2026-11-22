// Graphiques.jsx – Graphiques simples en SVG (courbes et barres), sans bibliothèque externe.

const LARGEUR = 640;

function graduations(max, n = 4) {
  if (max <= 0) return [0];
  const pas = Math.pow(10, Math.floor(Math.log10(max / n)));
  const multiple = [1, 2, 5, 10].find((m) => (max / (pas * m)) <= n) || 10;
  const unite = pas * multiple;
  return Array.from({ length: Math.floor(max / unite) + 2 }, (_, i) => i * unite).filter((v) => v <= max);
}
const fr = (v, d = 0) => v.toLocaleString("fr-FR", { maximumFractionDigits: d });
const court = (v) => (v >= 1e9 ? `${fr(v / 1e9, 1)} Md` : v >= 1e6 ? `${fr(v / 1e6, 1)} M` : v >= 1e3 ? `${fr(v / 1e3)} k` : fr(v, 2));

// series : [{ nom, couleur, valeurs: [..], axe: "gauche" | "droite" }] ; etiquettes : [..]
export function Courbes({ series, etiquettes, hauteur = 220 }) {
  if (!etiquettes?.length) return <div className="vide">Aucune donnée</div>;
  const m = { g: 48, d: 48, h: 12, b: 28 };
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
          <text key={i} x={x(i)} y={hauteur - 8} textAnchor="middle" className="axe">{e}</text>
        ))}
        {series.map((s) => (
          <polyline key={s.nom} fill="none" stroke={s.couleur} strokeWidth="2"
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
export function Barres({ donnees, hauteur = 220, format = (v) => fr(v, 2) }) {
  if (!donnees?.length) return <div className="vide">Aucune donnée</div>;
  const m = { g: 48, d: 12, h: 18, b: 28 };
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
      {donnees.map((d, i) => {
        const cx = m.g + pas * i + pas / 2;
        return (
          <g key={d.label}>
            <rect x={cx - largeur / 2} y={y(d.valeur)} width={largeur} height={Math.max(0, m.h + H - y(d.valeur))}
                  rx="3" fill={d.couleur || "#2f5bea"}><title>{`${d.label} : ${format(d.valeur)}`}</title></rect>
            <text x={cx} y={hauteur - 8} textAnchor="middle" className="axe">{d.label}</text>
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
