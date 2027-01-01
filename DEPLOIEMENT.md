# Mettre la plateforme en ligne (gratuit)

## Méthode utilisée : tunnel Cloudflare depuis le PC (sans compte, sans carte)

Render et Railway demandent une carte bancaire (ou ont suspendu leurs offres gratuites). La plateforme
est donc mise en ligne **depuis le PC** grâce à un tunnel Cloudflare : c'est la version complète (toute la
période de test, vrai modèle XGBoost) qui devient accessible par une adresse publique en https.

1. Une seule fois : `winget install --id Cloudflare.cloudflared`, puis fermer et rouvrir le terminal.
2. À chaque démonstration : `powershell -ExecutionPolicy Bypass -File .\en_ligne.ps1`
   Le script prépare le site, lance le serveur, ouvre le tunnel, affiche l'adresse
   `https://....trycloudflare.com`, la copie et l'ouvre dans le navigateur.
3. Le PC doit rester allumé ; l'adresse change à chaque lancement. Ne partager le lien qu'avec le jury.

Les sections suivantes décrivent l'autre méthode, préparée mais non utilisée faute d'offre gratuite
sans carte : un hébergement cloud (Render) avec une base de démonstration précalculée.

---

La plateforme est mise en ligne sur **Render**, en **un seul service** : la même adresse sert l'API
FastAPI, le temps réel (WebSocket) et le site React. Il n'y a rien d'autre à configurer (pas de CORS,
pas de second site). Render se met à jour tout seul à chaque `git push`.

## Pourquoi une « base de démonstration » ?

Un hébergement gratuit ne peut pas recevoir PaySim (470 Mo), les variables de l'étape 3, ni faire
tourner XGBoost confortablement. On procède donc ainsi :

1. Sur **ton PC**, le script `backend/exporter_demo.py` fait tourner le **vrai** modèle XGBoost sur
   24 heures de transactions. Il enregistre les scores et les motifs SHAP dans une petite base,
   `data/demo.db` (quelques dizaines de Mo).
2. **En ligne**, la plateforme relit ces résultats (`backend/moteur_precalcule.py`). Les alertes, les
   motifs et les niveaux affichés sont exactement ceux du modèle final. Si l'Expert technique change un
   seuil, l'effet est visible en ligne aussi.

Ta version locale, elle, reste complète (toute la période de test, vrai modèle).

## Étape 1 – Fabriquer la base de démonstration (sur ton PC, une fois)

Dans le terminal VS Code, environnement activé (`.\.venv\Scripts\Activate.ps1`) :

```powershell
python -m backend.exporter_demo
```

À la fin, le script affiche la taille du fichier et les comptes de démonstration (expert, clients).
Si le fichier dépasse 90 Mo (GitHub refuse les fichiers de plus de 100 Mo), relance avec moins d'heures :

```powershell
python -m backend.exporter_demo --heures 12 --preanalyse 4
```

Puis envoie-le sur GitHub, avec les fichiers de déploiement :

```powershell
git add data/demo.db Dockerfile .dockerignore render.yaml requirements-deploiement.txt
git commit -m "Base de démonstration pour la version en ligne"
git push
```

## Étape 2 – Créer le service sur Render (une fois, environ 10 minutes)

1. Va sur https://render.com et clique sur **Get Started**. Choisis **GitHub** pour te connecter, et
   autorise Render à lire le dépôt `pfa-fraude`.
2. Dans le tableau de bord, clique sur **New +** puis **Blueprint**.
3. Choisis le dépôt **Bassma-Chemaou/pfa-fraude**. Render trouve le fichier `render.yaml` tout seul.
4. Render demande la valeur de **GEMINI_API_KEY** : colle ta clé Gemini **ici, dans Render, et nulle
   part ailleurs**. Elle ne doit jamais être écrite dans un fichier envoyé sur GitHub.
   `PFA_CLE_SECRETE` est générée automatiquement.
5. Clique sur **Apply**. La première construction prend 5 à 10 minutes (suivre l'onglet **Logs**).
6. L'adresse du site apparaît en haut de la page, par exemple `https://pfa-fraude.onrender.com`.

Connexion : `admin` / `Admin2026!`, `analyste` / `Analyste2026!`, `expert` / `Expert2026!`, ou un
client (son numéro de compte affiché par `exporter_demo`, mot de passe `Client2026!`).

## À savoir pour la soutenance

- **Mise en veille :** l'offre gratuite endort le service après 15 minutes sans visite ; le réveil prend
  environ une minute. **Ouvre le lien 2 minutes avant de présenter.**
- **Remise à zéro :** à chaque réveil ou redéploiement, la base repart de `data/demo.db` (le disque de
  l'offre gratuite n'est pas conservé). Les alertes traitées pendant une démonstration ne sont donc
  pas gardées : c'est normal pour une démo.
- **Démonstration en direct :** en Administrateur, onglet Simulation, clique sur **Démarrer** : les
  heures restantes sont rejouées et les alertes arrivent en temps réel.
- **Plan B :** la version locale (`.\demarrer.ps1`) reste la référence ; garde-la prête sur le PC.

## Tester l'image Docker sur le PC (facultatif)

Avec Docker Desktop installé :

```powershell
docker build -t pfa-fraude .
docker run -p 8000:8000 -e GEMINI_API_KEY=ta_cle pfa-fraude
```

puis ouvrir http://localhost:8000.

## Pour le rapport (partie déploiement)

| Élément | Choix | Raison |
|---|---|---|
| Hébergement | Render, offre gratuite, service web Docker | gratuit, branché sur GitHub, accepte les WebSockets |
| Conteneur | `Dockerfile` en deux étapes (Node compile React, puis Python sert l'API et le site) | une seule adresse, même environnement partout |
| Modèle | scores précalculés par le vrai XGBoost (`exporter_demo.py`) | l'offre gratuite n'a pas la mémoire pour PaySim et XGBoost |
| Secrets | `GEMINI_API_KEY` dans les variables d'environnement de Render, `PFA_CLE_SECRETE` générée | aucune clé dans le code ni sur GitHub |
| Mise à jour | `autoDeploy` : chaque `git push` redéploie | livraison continue simple |
