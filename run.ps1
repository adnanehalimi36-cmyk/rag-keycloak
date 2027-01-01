# run.ps1 - installation et lancement sous Windows (Windows PowerShell 5.1 ou PowerShell 7)
#   powershell -ExecutionPolicy Bypass -File .\run.ps1          mode complet (Ollama, ~6 Go)
#   powershell -ExecutionPolicy Bypass -File .\run.ps1 -PetitPC vrai LLM pour un PC de 8 Go (qwen2.5:0.5b, ~2,6 Go à télécharger avec Ollama)
#   powershell -ExecutionPolicy Bypass -File .\run.ps1 -Leger   mode léger (sans modèle à télécharger)
param([switch]$Leger, [switch]$PetitPC)
$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot
$envPath = Join-Path $PSScriptRoot ".env"

function New-Secret {
    $bytes = New-Object byte[] 18
    [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    return ([Convert]::ToBase64String($bytes) -replace '[+/=]', '')
}

function Set-EnvVar([string]$Name, [string]$Value) {
    $out = New-Object System.Collections.Generic.List[string]
    $found = $false
    foreach ($line in [System.IO.File]::ReadAllLines($envPath)) {
        if ($line -match "^$Name=") { $out.Add("$Name=$Value"); $found = $true } else { $out.Add($line) }
    }
    if (-not $found) { $out.Add("$Name=$Value") }
    [System.IO.File]::WriteAllLines($envPath, $out.ToArray())   # UTF-8 sans BOM
}

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host "Docker est introuvable : installez Docker Desktop puis relancez ce script."
    exit 1
}

if (-not (Test-Path $envPath)) {
    $out = New-Object System.Collections.Generic.List[string]
    foreach ($line in [System.IO.File]::ReadAllLines((Join-Path $PSScriptRoot ".env.example"))) {
        if ($line -match '^(KC_ADMIN_PASSWORD|DEMO_USER_PASSWORD|KC_CLIENT_SECRET|KC_EVAL_CLIENT_SECRET)=') {
            $out.Add("$($Matches[1])=$(New-Secret)")
        } else { $out.Add($line) }
    }
    [System.IO.File]::WriteAllLines($envPath, $out.ToArray())
    Write-Host ".env créé avec des secrets aléatoires."
}

if ($Leger) {
    Set-EnvVar "COMPOSE_PROFILES" ""; Set-EnvVar "EMBED_BACKEND" "hashing"; Set-EnvVar "LLM_BACKEND" "extractive"
    Write-Host "Mode léger : sans Ollama (embedding lexical, réponses extractives)."
} elseif ($PetitPC) {
    Set-EnvVar "COMPOSE_PROFILES" "llm"; Set-EnvVar "EMBED_BACKEND" "hashing"; Set-EnvVar "LLM_BACKEND" "ollama-guide"
    Set-EnvVar "LLM_MODEL" "qwen2.5:0.5b"; Set-EnvVar "LLM_NUM_CTX" "2048"; Set-EnvVar "LLM_NUM_THREAD" "4"
    Write-Host "Mode petit PC : LLM local qwen2.5:0.5b guidé par le lecteur (premier lancement = ~2,6 Go avec Ollama)."
} else {
    Set-EnvVar "COMPOSE_PROFILES" "llm"; Set-EnvVar "EMBED_BACKEND" "ollama"; Set-EnvVar "LLM_BACKEND" "ollama"
    Set-EnvVar "LLM_MODEL" "qwen2.5:3b"; Set-EnvVar "LLM_NUM_CTX" "4096"; Set-EnvVar "LLM_NUM_THREAD" "0"
    Write-Host "Mode complet : premier lancement = téléchargement des modèles (~3 Go)."
}

New-Item -ItemType Directory -Force -Path "logs", "eval\results" | Out-Null
$env:GIT_COMMIT = "inconnu"
try { $commit = (& git rev-parse HEAD 2>$null); if ($LASTEXITCODE -eq 0 -and $commit) { $env:GIT_COMMIT = $commit } } catch { }

docker compose up -d --build --remove-orphans
if ($LASTEXITCODE -ne 0) { Write-Host "docker compose a échoué : Docker Desktop est-il démarré ?"; exit 1 }

Write-Host "Indexation en cours (suivi : docker compose logs -f ingest)..."
while ($true) {
    $states = @(docker compose ps -a --format "{{.Service}} {{.State}} {{.ExitCode}}")
    if ($states | Where-Object { $_ -like "app running*" }) { break }
    $ingest = $states | Where-Object { $_ -like "ingest exited*" }
    if ($ingest -and ($ingest -ne "ingest exited 0")) { Write-Host "L'indexation a échoué : docker compose logs ingest"; exit 1 }
    Start-Sleep -Seconds 5
}

$password = (Select-String -Path $envPath -Pattern '^DEMO_USER_PASSWORD=(.*)$').Matches[0].Groups[1].Value
Write-Host ""
Write-Host "Prêt.  Application : http://localhost:8000   Keycloak : http://localhost:8080"
Write-Host "Mot de passe des comptes de démonstration : $password"
Write-Host "Guide de test pas à pas : GUIDE_TEST.md"
