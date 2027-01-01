"""
migrer_v2.py – Met à jour une base existante vers la version 2, SANS perdre les données.

Changements :
  1. rôles « Expert technique » et « Client » acceptés dans la table des utilisateurs
  2. table reponses_client (Espace client) ; suppression des notifications simulées (SMS / courriels)
  3. création des comptes de démonstration : un Expert technique et quelques clients PaySim

Lancement (une seule fois, plateforme arrêtée) :  python -m backend.migrer_v2
Le script peut être relancé sans risque : il ne refait que ce qui manque.
"""
from backend.base import connexion, creer_tables, journaliser
from backend.config import ANALYSTE, CHEMIN_BASE, CLIENT, EXPERT, MDP_CLIENT_DEMO
from backend.utilisateurs import creer_utilisateur

EXPERT_DEMO = ("expert", "Expert technique IA", "Expert2026!")
# Second analyste : on ne partage une alerte qu'avec un autre analyste (démonstration du partage)
ANALYSTE2_DEMO = ("analyste2", "Analyste fraude 2", "Analyste2026!")
NB_CLIENTS_DEMO = 4


def _roles_a_jour(conn):
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'utilisateurs'").fetchone()
    return sql is None or "Client" in sql[0]


def mettre_a_jour_table_utilisateurs(conn):
    """SQLite ne sait pas modifier une contrainte CHECK : on recrée la table et on recopie les lignes."""
    if _roles_a_jour(conn):
        return False
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.executescript("""
        ALTER TABLE utilisateurs RENAME TO utilisateurs_v1;
        CREATE TABLE utilisateurs (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            nom_utilisateur  TEXT NOT NULL UNIQUE,
            nom_complet      TEXT NOT NULL,
            role             TEXT NOT NULL CHECK (role IN ('Administrateur', 'Analyste', 'Expert technique', 'Client')),
            mot_de_passe     TEXT NOT NULL,
            actif            INTEGER NOT NULL DEFAULT 1,
            cree_le          TEXT NOT NULL
        );
        INSERT INTO utilisateurs SELECT * FROM utilisateurs_v1;
        DROP TABLE utilisateurs_v1;
    """)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.commit()
    return True


def supprimer_notifications(conn):
    existe = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'notifications'").fetchone()
    conn.execute("DROP TABLE IF EXISTS notifications")
    conn.execute("DELETE FROM historique_alertes WHERE action = 'Notification du client'")
    conn.execute("DELETE FROM parametres WHERE cle = 'niveau_notification_client'")
    conn.commit()
    return existe is not None


def comptes_clients_demo(conn, nombre=NB_CLIENTS_DEMO):
    """
    Comptes PaySim qui serviront de clients de démonstration : les émetteurs d'opérations déjà
    alertées (niveau Élevé d'abord) ; à défaut, les émetteurs des premières fraudes de la période
    rejouée, pour qu'ils aient une alerte dès les premières heures de la simulation.
    """
    comptes = [r[0] for r in conn.execute(
        """SELECT t.compte_emetteur FROM alertes a JOIN transactions t ON t.id = a.id_transaction
           ORDER BY CASE a.niveau WHEN 'Élevé' THEN 0 ELSE 1 END, t.step LIMIT ?""", (nombre,))]
    if len(comptes) < nombre:
        comptes += [r[0] for r in conn.execute(
            """SELECT compte_emetteur FROM transactions WHERE fraude_reelle = 1 AND type IN ('TRANSFER', 'CASH_OUT')
               ORDER BY step, montant DESC LIMIT ?""", (nombre * 3,)) if r[0] not in comptes]
    return list(dict.fromkeys(comptes))[:nombre]


def creer_comptes_demo(conn):
    """Crée l'Expert technique et les clients de démonstration s'ils n'existent pas. Renvoie les identifiants."""
    existants = {r[0] for r in conn.execute("SELECT nom_utilisateur FROM utilisateurs")}
    crees = []
    for (nom, complet, mdp), role in ((EXPERT_DEMO, EXPERT), (ANALYSTE2_DEMO, ANALYSTE)):
        if nom not in existants:
            creer_utilisateur(conn, nom, complet, mdp, role)
            crees.append((nom, mdp, role))
    deja_clients = conn.execute("SELECT COUNT(*) FROM utilisateurs WHERE role = ?", (CLIENT,)).fetchone()[0]
    if deja_clients == 0:
        for compte in comptes_clients_demo(conn):
            ligne = conn.execute("SELECT nom_client FROM comptes WHERE id_compte = ?", (compte,)).fetchone()
            creer_utilisateur(conn, compte, (ligne and ligne[0]) or f"Client {compte}", MDP_CLIENT_DEMO, CLIENT)
            crees.append((compte, MDP_CLIENT_DEMO, CLIENT))
    return crees


def main():
    if not CHEMIN_BASE.exists():
        raise SystemExit(f"Base introuvable : {CHEMIN_BASE}. Lancer d'abord : python -m backend.charger_donnees")
    conn = connexion()
    roles = mettre_a_jour_table_utilisateurs(conn)
    creer_tables(conn)                      # crée reponses_client si besoin
    notif = supprimer_notifications(conn)
    crees = creer_comptes_demo(conn)
    journaliser(conn, "système", "Migration version 2",
                {"roles": roles, "notifications_supprimees": notif, "comptes_crees": [c[0] for c in crees]})
    conn.close()
    print("Migration terminée.")
    print(f"  - rôles Expert technique et Client : {'ajoutés' if roles else 'déjà présents'}")
    print(f"  - notifications simulées (SMS / courriels) : {'supprimées' if notif else 'déjà absentes'}")
    if crees:
        print("  - comptes de démonstration créés :")
        for nom, mdp, role in crees:
            print(f"      {role:<17} identifiant : {nom:<14} mot de passe : {mdp}")
    else:
        print("  - comptes de démonstration : déjà présents")


if __name__ == "__main__":
    main()
