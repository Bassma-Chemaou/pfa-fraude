// GrapheReseau.jsx – Graphe transactionnel interactif (Cytoscape) : comptes = nœuds, transactions = flèches.
import { useEffect, useRef } from "react";
import cytoscape from "cytoscape";
import { montant } from "../api";

const COULEURS = { "Élevé": "#dc2626", "Modéré": "#ea580c", "Faible": "#16a34a" };

export default function GrapheReseau({ graphe, surClicCompte, surClicTransaction, hauteur = 460 }) {
  const conteneur = useRef();
  useEffect(() => {
    if (!graphe || !conteneur.current) return;
    const cy = cytoscape({
      container: conteneur.current,
      elements: [
        ...graphe.noeuds.map((n) => ({ data: { id: n.id, label: n.id, niveau: n.niveau, central: n.central ? 1 : 0 } })),
        ...graphe.aretes.map((a) => ({
          data: { id: `t${a.id}`, source: a.source, target: a.cible, niveau: a.niveau, idTx: a.id,
                  label: montant(a.montant) },
        })),
      ],
      style: [
        { selector: "node", style: {
            "background-color": (n) => COULEURS[n.data("niveau")] || "#64748b", label: "data(label)",
            "font-size": 10, color: "#1f2937", "text-valign": "bottom", "text-margin-y": 6,
            width: (n) => (n.data("central") ? 44 : 30), height: (n) => (n.data("central") ? 44 : 30),
            "border-width": (n) => (n.data("central") ? 4 : 2), "border-color": "#1f2a44" } },
        { selector: "edge", style: {
            width: 2.5, "line-color": (e) => COULEURS[e.data("niveau")] || "#94a3b8",
            "target-arrow-color": (e) => COULEURS[e.data("niveau")] || "#94a3b8",
            "target-arrow-shape": "triangle", "curve-style": "bezier", label: "data(label)", "text-rotation": "autorotate", "text-margin-y": -8,
            "font-size": 8, "text-wrap": "wrap", "text-background-color": "#fff", "text-background-opacity": 0.85,
            "text-background-padding": 2, color: "#374151" } },
      ],
      layout: { name: graphe.noeuds.length > 2 ? "cose" : "grid", animate: false, padding: 40, nodeRepulsion: 12000, idealEdgeLength: 140 },
      wheelSensitivity: 0.3,
    });
    cy.on("tap", "node", (e) => surClicCompte?.(e.target.id()));
    cy.on("tap", "edge", (e) => surClicTransaction?.(e.target.data("idTx")));
    return () => cy.destroy();
  }, [graphe, surClicCompte, surClicTransaction]);

  return (
    <div>
      <div ref={conteneur} className="graphe-reseau" style={{ height: hauteur }} />
      <div className="legende">
        <span><i style={{ background: COULEURS["Faible"] }} />Risque faible</span>
        <span><i style={{ background: COULEURS["Modéré"] }} />Risque modéré</span>
        <span><i style={{ background: COULEURS["Élevé"] }} />Risque élevé</span>
        <span>Compte central : contour épais · cliquer un compte pour l'explorer, une flèche pour la transaction</span>
      </div>
    </div>
  );
}
