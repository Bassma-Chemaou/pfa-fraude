# =====================================================================
# en_ligne.ps1 - Met la plateforme EN LIGNE depuis ce PC (tunnel Cloudflare, gratuit, sans compte)
#   1. prépare le site React (dossier frontend/dist)
#   2. lance le serveur (API + site) sur le port 8000       -> fenêtre 1
#   3. ouvre le tunnel Cloudflare                            -> fenêtre 2
#   4. affiche l'adresse publique https://....trycloudflare.com et l'ouvre dans le navigateur
# Utilisation (dans le dossier du projet) :  powershell -ExecutionPolicy Bypass -File .\en_ligne.ps1
# Pour arrêter : fermer les deux fenêtres. Le PC doit rester allumé pendant la démonstration.
# Prérequis (une fois) : winget install --id Cloudflare.cloudflared
# =====================================================================
$ErrorActionPreference = "Stop"
$projet = $PSScriptRoot
Set-Location $projet

function Etape($texte) { Write-Host "`n>> $texte" -ForegroundColor Cyan }
function Erreur($texte) { Write-Host "ERREUR : $texte" -ForegroundColor Red; Read-Host "Appuyer sur Entrée pour fermer"; exit 1 }

# --- Vérifications -----------------------------------------------------
$python = "$projet\.venv\Scripts\python.exe"
if (-not (Test-Path $python)) { Erreur "environnement Python introuvable (.venv)." }
if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
    Erreur "cloudflared introuvable. L'installer avec : winget install --id Cloudflare.cloudflared (puis rouvrir le terminal)."
}
$occupe = $true
try { Invoke-RestMethod "http://127.0.0.1:8000/api/sante" -TimeoutSec 2 | Out-Null } catch { $occupe = $false }
if ($occupe) { Erreur "le port 8000 est déjà utilisé (demarrer.ps1 ou un autre serveur tourne ?). Fermer ses fenêtres puis relancer." }

# --- 1. Site React -------------------------------------------------------
Etape "Préparation du site (une minute environ)"
if (-not (Test-Path "$projet\frontend\node_modules\@fontsource\manrope")) {
    Push-Location "$projet\frontend"; npm install; Pop-Location
}
Push-Location "$projet\frontend"; npm run build; $code = $LASTEXITCODE; Pop-Location
if ($code -ne 0) { Erreur "la préparation du site a échoué (npm run build)." }

& $python -m backend.migrer_v2 | Out-Null

# --- 2. Serveur ----------------------------------------------------------
Etape "Démarrage du serveur (fenêtre 1)"
Start-Process powershell -WorkingDirectory $projet -ArgumentList @(
    "-NoExit", "-Command",
    "`$Host.UI.RawUI.WindowTitle = 'PFA - Serveur (port 8000)'; & '$python' -m uvicorn backend.api:app --host 127.0.0.1 --port 8000"
)
$pret = $false
for ($i = 0; $i -lt 90; $i++) {
    try { Invoke-RestMethod "http://127.0.0.1:8000/api/sante" -TimeoutSec 2 | Out-Null; $pret = $true; break }
    catch { Start-Sleep -Seconds 2 }
}
if (-not $pret) { Erreur "le serveur ne répond pas. Regarder les messages de la fenêtre 1." }
Write-Host "Serveur prêt." -ForegroundColor Green

# --- 3. Tunnel Cloudflare --------------------------------------------------
Etape "Ouverture du tunnel Cloudflare (fenêtre 2)"
$journal = Join-Path $env:TEMP "pfa_tunnel.log"
Remove-Item $journal -ErrorAction SilentlyContinue
Start-Process powershell -ArgumentList @(
    "-NoExit", "-Command",
    "`$Host.UI.RawUI.WindowTitle = 'PFA - Tunnel Cloudflare (ne pas fermer)'; cloudflared tunnel --url http://localhost:8000 --logfile '$journal'"
)
$adresse = $null
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 1
    if (Test-Path $journal) {
        $trouve = Select-String -Path $journal -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" | Select-Object -First 1
        if ($trouve) { $adresse = $trouve.Matches[0].Value; break }
    }
}
if (-not $adresse) { Erreur "le tunnel n'a pas donné d'adresse. Regarder les messages de la fenêtre 2." }

# --- 4. Adresse publique -----------------------------------------------------
Write-Host ""
Write-Host "=============================================================" -ForegroundColor Green
Write-Host " PLATEFORME EN LIGNE :  $adresse" -ForegroundColor Green
Write-Host "=============================================================" -ForegroundColor Green
Write-Host " - Sur un téléphone, l'adresse peut mettre 1 à 3 minutes à répondre."
Write-Host " - Ne partager ce lien qu'avec l'encadrante et le jury."
Write-Host " - Pour arrêter : fermer les fenêtres 'Serveur' et 'Tunnel'."
Set-Clipboard -Value $adresse
Write-Host " (adresse copiée dans le presse-papiers)" -ForegroundColor DarkGray
Start-Sleep -Seconds 3
Start-Process $adresse
Read-Host "`nAppuyer sur Entrée pour fermer cette fenêtre (la plateforme reste en ligne)"
