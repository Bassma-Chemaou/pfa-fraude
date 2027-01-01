# Installer la version 2 sur ton PC

Ce qui change : l'Expert technique (page Modèle IA), le Client (Espace client, sans SMS), une seule
courbe dans l'Analyse temporelle, un guide en haut de chaque page, le nouveau style, et la mise en ligne.

## 1. Copier les fichiers

1. Ferme les deux fenêtres de la plateforme si elle tourne.
2. Ouvre `PFA_version2_fichiers.zip` et **copie son contenu dans `pfa-fraude`**, en remplaçant les
   fichiers existants. Le zip a les mêmes dossiers (`backend`, `frontend`, `tests`…) : Windows propose
   de remplacer, accepte.
   - Fichiers **nouveaux** : `backend/modele_ia.py`, `backend/migrer_v2.py`, `backend/moteur_precalcule.py`,
     `backend/exporter_demo.py`, `frontend/src/pages/ModeleIA.jsx`, `frontend/src/pages/EspaceClient.jsx`,
     `frontend/src/guides.js`, `tests/test_version2.py`, `tests/test_deploiement.py`, `Dockerfile`,
     `.dockerignore`, `render.yaml`, `requirements-deploiement.txt`, `DEPLOIEMENT.md`, ce guide.
   - Aucun fichier n'est à supprimer.

## 2. Installer et tester (terminal VS Code, dans `pfa-fraude`)

```powershell
.\.venv\Scripts\Activate.ps1
cd frontend
npm install
cd ..
python -m backend.migrer_v2
python -m pytest -q
```

- `npm install` ajoute les deux polices de la nouvelle interface.
- `migrer_v2` met ta base à jour **sans rien perdre**. Il affiche les comptes créés : l'Expert et
  4 clients. **Note les numéros de compte des clients** : ce sont leurs identifiants de connexion.
- Tous les tests doivent passer (environ 119 sur ton PC, où XGBoost est installé).

## 3. Lancer

```powershell
.\demarrer.ps1
```

`demarrer.ps1` refait la migration et l'installation tout seul si besoin : pour les lancements
suivants, cette seule commande suffit.

## 4. Comptes pour la démonstration

| Profil | Identifiant | Mot de passe | Ce qu'il voit |
|---|---|---|---|
| Administrateur | `admin` | `Admin2026!` | simulation, utilisateurs, import, journal |
| Analyste | `analyste` | `Analyste2026!` | alertes, investigation, graphe, temps, assistant |
| Expert technique | `expert` | `Expert2026!` | tout ce que voit l'analyste + **Modèle IA** |
| Client | numéro de compte (ex. `C1231006815`) | `Client2026!` | son **Espace client** uniquement |

Pour créer d'autres clients : Administration → Utilisateurs → rôle **Client**, avec un numéro de
compte PaySim comme identifiant.

## 5. Scénario de démonstration conseillé (5 minutes)

1. **Admin** → Administration → Simulation : **Avancer d'un coup** de 24 heures, puis **Démarrer** en vitesse lente.
2. **Analyste** : le tableau de bord se remplit en direct ; ouvrir une alerte rouge.
3. **Client** (autre navigateur ou fenêtre privée) : se connecter avec son numéro de compte, répondre
   « Ce n'est pas moi ». Chez l'analyste, une notification arrive et la réponse s'affiche dans
   l'investigation. **Le statut ne change pas tout seul** : c'est l'analyste qui confirme. Argument
   pour le jury : un fraudeur ayant volé l'accès du client pourrait répondre « c'est moi ».
4. **Analyse temporelle** : « Tous les comptes », puis cliquer un compte actif pour voir son solde.
5. **Expert** → Modèle IA : parcourir les onglets (données, métriques, comparaison, modèle final, SHAP,
   assistant, seuils).

## 6. Envoyer sur GitHub

```powershell
git status
git add -A
git commit -m "Version 2 : Expert technique, Espace client, guides, nouveau style, déploiement"
git push
```

Vérifie dans `git status` que `.env` n'apparaît pas. Ensuite, pour la mise en ligne, suis `DEPLOIEMENT.md`.
