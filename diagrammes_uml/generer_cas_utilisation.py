"""
Génère le diagramme de cas d'utilisation avec des positions fixes (Graphviz, moteur neato -n).
Lancement : python generer_cas_utilisation.py   ->  cas_utilisation.dot / .png / .pdf / .svg
"""
import subprocess
from PIL import Image, ImageDraw, ImageFont

POLICE = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
PT = 72  # points par pouce


def acteur(fichier, nom, couleur):
    """Bonhomme UML avec son nom en dessous, dans une seule image."""
    lignes = nom.split("\n")
    f = ImageFont.truetype(POLICE, 26)
    largeur = max(260, max(int(f.getlength(l)) + 20 for l in lignes))
    h = 190 + 32 * len(lignes)
    im = Image.new("RGBA", (largeur, h), (255, 255, 255, 0))
    d = ImageDraw.Draw(im)
    cx, w = largeur // 2, 5
    d.ellipse((cx - 22, 6, cx + 22, 50), outline=couleur, width=w)
    d.line((cx, 50, cx, 115), fill=couleur, width=w)
    d.line((cx - 42, 72, cx + 42, 72), fill=couleur, width=w)
    d.line((cx, 115, cx - 36, 175), fill=couleur, width=w)
    d.line((cx, 115, cx + 36, 175), fill=couleur, width=w)
    for i, l in enumerate(lignes):
        d.text((cx, 190 + 32 * i), l, font=f, fill=(20, 20, 20), anchor="ma")
    im.save(fichier, dpi=(200, 200))
    return largeur / 130, h / 130      # taille en pouces


X1, X2, XG, XD = 4.3, 9.0, 0.5, 12.9   # colonnes : cas de base, cas inclus/étendus, acteurs gauche/droite

ACTEURS = {
    "Analyste": ("Analyste", XG, 17.0, (31, 42, 68)),
    "Administrateur": ("Administrateur", XG, 8.2, (31, 42, 68)),
    "Simulateur": ("Flux de transactions\n(simulateur)", XG, 4.85, (90, 90, 90)),
    "LLM": ("Service LLM\n(OpenRouter)", XD, 11.0, (90, 90, 90)),
    "Client": ("Client\n(coordonnées fictives)", XD, 3.6, (90, 90, 90)),
}

CAS = {  # id: (texte, x, y)
    "auth": ("S'authentifier", X1, 22.4),
    "tableau": ("Consulter le tableau de bord", X1, 21.5),
    "transac": ("Rechercher, filtrer et trier\nles transactions", X1, 20.5),
    "detail": ("Consulter le détail\nd'une transaction", X2, 20.5),
    "graphe": ("Explorer le graphe\ntransactionnel", X1, 19.5),
    "temporel": ("Consulter l'analyse\ntemporelle", X1, 18.5),
    "stats": ("Consulter les indicateurs\net statistiques", X1, 17.5),

    "alertes": ("Consulter les alertes", X1, 15.9),
    "traiter": ("Traiter une alerte\n(changer le statut)", X1, 14.9),
    "motifs": ("Consulter les motifs de\nsignalement (SHAP)", X2, 15.4),
    "histo": ("Consulter l'historique\nd'une alerte", X2, 14.3),
    "commenter": ("Commenter une alerte", X1, 13.9),
    "partager": ("Partager une alerte\navec un collègue", X1, 12.9),

    "question": ("Interroger l'assistant", X1, 11.0),
    "donnees": ("Rechercher les données\nautorisées", X2, 11.0),

    "users": ("Gérer les utilisateurs\net les rôles", X1, 9.3),
    "params": ("Configurer les paramètres\n(seuils, notifications)", X1, 8.4),
    "importer": ("Importer un fichier de\ntransactions (CSV)", X1, 7.5),
    "qualite": ("Vérifier la qualité\ndu fichier", X2, 7.5),
    "journal": ("Consulter le journal\nd'activité", X1, 6.6),

    "analyser": ("Analyser une transaction\n(score et niveau de risque)", X1, 4.85),
    "structure": ("Détecter les structures\nsuspectes du graphe", X2, 4.85),
    "generer": ("Générer une alerte", X1, 3.6),
    "notifier": ("Notifier le client\n(courriel / SMS simulé)", X2, 3.6),
}

GROUPES = [  # (titre, y_haut, y_bas)
    ("Consultation et analyse", 23.05, 16.95),
    ("Gestion des alertes", 16.55, 12.35),
    ("Assistant conversationnel", 11.75, 10.45),
    ("Administration", 9.95, 6.05),
    ("Traitements automatiques", 5.55, 2.95),
]

ASSOCIATIONS = [("Analyste", c) for c in
                ["auth", "tableau", "transac", "graphe", "temporel", "stats",
                 "alertes", "traiter", "commenter", "partager", "question"]] + \
               [("Administrateur", c) for c in ["users", "params", "importer", "journal"]] + \
               [("Simulateur", "analyser"), ("donnees", "LLM"), ("notifier", "Client")]

# (source, cible, étiquette) : la flèche va de la source vers la cible
DEPENDANCES = [
    ("traiter", "motifs", "«include»"), ("traiter", "histo", "«include»"),
    ("question", "donnees", "«include»"), ("importer", "qualite", "«include»"),
    ("analyser", "structure", "«include»"),
    ("detail", "transac", "«extend»"),
    ("generer", "analyser", "«extend»\n[score ≥ seuil]"),
    ("notifier", "generer", "«extend»\n[niveau ≥ seuil\nde notification]"),
]


def p(x, y):
    return f'"{x * PT:.1f},{y * PT:.1f}!"'


def main():
    L = ['digraph G {',
         ' graph [splines=false, outputorder=nodesfirst, bgcolor=white, pad=0.2,',
         '        label="Diagramme de cas d\'utilisation – Plateforme intelligente de détection des fraudes bancaires",',
         '        labelloc=t, fontname="DejaVu Sans", fontsize=20];',
         ' node [fontname="DejaVu Sans", fontsize=12];',
         ' edge [fontname="DejaVu Sans", fontsize=10, arrowhead=none, color="#333333", penwidth=1.1];']

    # cadre du système et groupes (boîtes dessinées en premier, derrière)
    xm = (X1 + X2) / 2
    L.append(f' systeme [shape=box, style="rounded", penwidth=2, color="#1F2A44", label="Plateforme de détection des fraudes", '
             f'labelloc=t, fontsize=16, fontcolor="#1F2A44", width=10.6, height=21.2, fixedsize=true, pos={p(xm, 13.15)}];')
    for i, (titre, haut, bas) in enumerate(GROUPES):
        L.append(f' g{i} [shape=box, style="rounded,dashed", color="#7A869A", label="{titre}", labelloc=t, fontsize=13, '
                 f'fontcolor="#4A5568", width=9.9, height={haut - bas:.2f}, fixedsize=true, pos={p(xm, (haut + bas) / 2)}];')

    for nid, (nom, x, y, coul) in ACTEURS.items():
        w, h = acteur(f"acteur_{nid}.png", nom, coul)
        L.append(f' {nid} [shape=none, label="", image="acteur_{nid}.png", width={w:.2f}, height={h:.2f}, '
                 f'fixedsize=true, pos={p(x, y)}];')

    for cid, (texte, x, y) in CAS.items():
        t = texte.replace("\n", "\\n")
        L.append(f' {cid} [shape=ellipse, style=filled, fillcolor="#EEF3FC", color="#2F5BEA", label="{t}", '
                 f'width=3.0, height=0.62, fixedsize=true, pos={p(x, y)}];')

    for a, b in ASSOCIATIONS:
        L.append(f' {a} -> {b};')
    L.append(' Administrateur -> Analyste [arrowhead=onormal, arrowsize=1.6, penwidth=1.4, color="#1F2A44"];')
    for a, b, lab in DEPENDANCES:
        lab = lab.replace("\n", "\\n")
        L.append(f' {a} -> {b} [style=dashed, arrowhead=vee, color="#2F5BEA", fontcolor="#2F5BEA", label="{lab}"];')
    L.append('}')

    open("cas_utilisation.dot", "w", encoding="utf-8").write("\n".join(L))
    for fmt in ["png", "pdf", "svg"]:
        subprocess.run(["neato", "-n", f"-T{fmt}", "-Gdpi=130", "cas_utilisation.dot",
                        "-o", f"cas_utilisation.{fmt}"], check=True)
    print("ok")


if __name__ == "__main__":
    main()
