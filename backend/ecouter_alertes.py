"""
ecouter_alertes.py – Petit client de test : se connecte au canal temps réel (WebSocket)
et affiche les alertes au moment où elles arrivent (en attendant l'interface React).

Lancement (l'API doit tourner dans un autre terminal) :
    python -m backend.ecouter_alertes
"""
import json

import httpx
from websockets.sync.client import connect

API = "http://127.0.0.1:8000"


def main(nom="analyste", mot_de_passe="Analyste2026!"):
    import sys
    if len(sys.argv) == 3:                    # python -m backend.ecouter_alertes <nom> <mot de passe>
        nom, mot_de_passe = sys.argv[1], sys.argv[2]
    r = httpx.post(f"{API}/api/auth/connexion", data={"username": nom, "password": mot_de_passe})
    r.raise_for_status()
    jeton = r.json()["access_token"]
    print(f"Connecté en tant que {nom}. En attente des alertes... (Ctrl+C pour quitter)\n")

    with connect(f"ws://127.0.0.1:8000/ws?jeton={jeton}") as ws:
        for brut in ws:
            m = json.loads(brut)
            if m["type"] == "step":
                print(f"[{m['date_heure']}] heure {m['step']} : {m['transactions']:,} transactions analysées, "
                      f"{m['nb_alertes']} alerte(s)")
            elif m["type"] == "alerte":
                a = m["alerte"]
                print(f"   ⚠ Alerte {a['id']} | niveau {a['niveau']} | {a['type']} | {a['montant']:,.2f} DH | "
                      f"{' → '.join(a['comptes'][:3])}")
                print(f"      motif principal : {a['motif_principal']}")
                if a.get("client_notifie"):
                    print(f"      client notifié : {a['client_notifie']}")
            elif m["type"] == "partage":
                p = m["partage"]
                print(f"   📨 {p['expediteur']} vous a partagé l'alerte {p['id_alerte']} ({p['type_fraude']}) : "
                      f"{p.get('message') or ''}")
            elif m["type"] == "accuse_reception":
                p = m["partage"]
                etats = ", ".join(f"{d['destinataire']} : {d['statut']}" for d in p["destinataires"])
                print(f"   ✔ Accusé de réception pour le partage {p['id']} – {etats}")
            elif m["type"] == "fin_simulation":
                print("Simulation terminée : toutes les transactions ont été analysées.")
            else:
                print(m)


if __name__ == "__main__":
    main()
