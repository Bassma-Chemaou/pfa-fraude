# =====================================================================
# demarrer.ps1 - Lance la plateforme de détection des fraudes (PFA)
#   1. API backend (FastAPI)  -> fenêtre 1, http://127.0.0.1:8000
#   2. Interface React (Vite) -> fenêtre 2, http://localhost:5173
#   3. Ouvre le navigateur quand tout est prêt
# Utilisation (dans le dossier du projet) :  .\demarrer.ps1
# Si Windows bloque le script :  powershell -ExecutionPolicy Bypass -File .\demarrer.ps1
# Pour arrêter : fermer les deux fenêtres (ou Ctrl+C dans chacune).
# =====================================================================
$ErrorActionPreference = "Stop"
$projet = $PSScriptRoot
Set-Location $projet

function Etape($texte) { Write-Host "`n>> $texte" -ForegroundColor Cyan }
function Erreur($texte) { Write-Host "ERREUR : $texte" -ForegroundColor Red; Read-Host "Appuyer sur Entrée pour fermer"; exit 1 }

# --- Vérifications -----------------------------------------------------
Etape "Vérification du projet"
if (-not (Test-Path "$projet\.venv\Scripts\python.exe")) {
    Erreur "environnement Python introuvable. Le créer avec : python -m venv .venv ; .venv\Scripts\pip install -r requirements.txt"
}
if (-not (Test-Path "$projet\.env")) {
    Write-Host "Attention : fichier .env absent (clé secrète et clé Gemini). L'assistant ne fonctionnera pas." -ForegroundColor Yellow
}
if (-not (Test-Path "$projet\resultats\modele_final\modele_final.joblib")) {
    Erreur "modèle final introuvable. Lancer d'abord les étapes ml (python -m ml.etape4_modele_final)."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Erreur "Node.js / npm introuvable. Installer Node.js depuis https://nodejs.org"
}

$python = "$projet\.venv\Scripts\python.exe"

if (-not (Test-Path "$projet\data\plateforme.db")) {
    Etape "Base de données absente : création (plusieurs minutes, une seule fois)"
    & $python -m backend.charger_donnees
    if ($LASTEXITCODE -ne 0) { Erreur "le chargement de la base a échoué." }
}

# Version 2 : met la base à jour (rôles Expert technique et Client, réponses des clients).
# Sans risque : le script ne refait que ce qui manque, et ne supprime aucune donnée.
Etape "Mise à jour de la base (version 2)"
& $python -m backend.migrer_v2
if ($LASTEXITCODE -ne 0) { Erreur "la mise à jour de la base a échoué." }

# node_modules absent, ou nouvelles dépendances de la version 2 (polices) pas encore installées
if (-not (Test-Path "$projet\frontend\node_modules\@fontsource\manrope")) {
    Etape "Installation des dépendances de l'interface (une seule fois)"
    Push-Location "$projet\frontend"; npm install; $code = $LASTEXITCODE; Pop-Location
    if ($code -ne 0) { Erreur "npm install a échoué." }
}

# --- Lancement ------------------------------------------------------------
Etape "Démarrage de l'API backend (fenêtre 1)"
Start-Process powershell -WorkingDirectory $projet -ArgumentList @(
    "-NoExit", "-Command",
    "`$Host.UI.RawUI.WindowTitle = 'PFA - API backend (port 8000)'; & '$python' -m uvicorn backend.api:app --reload --port 8000"
)

Etape "Attente de l'API (chargement du modèle et des variables)..."
$pret = $false
for ($i = 0; $i -lt 90; $i++) {
    try { Invoke-RestMethod "http://127.0.0.1:8000/api/sante" -TimeoutSec 2 | Out-Null; $pret = $true; break }
    catch { Start-Sleep -Seconds 2 }
}
if (-not $pret) { Erreur "l'API ne répond pas après 3 minutes. Regarder les messages de la fenêtre 1." }
Write-Host "API prête." -ForegroundColor Green

Etape "Démarrage de l'interface React (fenêtre 2)"
Start-Process powershell -WorkingDirectory "$projet\frontend" -ArgumentList @(
    "-NoExit", "-Command",
    "`$Host.UI.RawUI.WindowTitle = 'PFA - Interface React (port 5173)'; npm run dev"
)

$pret = $false
for ($i = 0; $i -lt 60; $i++) {
    try { Invoke-WebRequest "http://localhost:5173" -UseBasicParsing -TimeoutSec 2 | Out-Null; $pret = $true; break }
    catch { Start-Sleep -Seconds 1 }
}
if (-not $pret) { Erreur "l'interface ne répond pas. Regarder les messages de la fenêtre 2." }

Etape "Ouverture du navigateur"
Start-Process "http://localhost:5173"
Write-Host "`nPlateforme démarrée : http://localhost:5173" -ForegroundColor Green
Write-Host "Documentation de l'API : http://127.0.0.1:8000/docs"
Write-Host "Pour arrêter : fermer les deux fenêtres PFA.`n"
