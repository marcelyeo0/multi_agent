# Lance un run de démonstration puis ouvre les pages (Windows PowerShell 5.1+).
#   .\demo.ps1                  profil CSEE, mode lu dans .env (mock par défaut)
#   .\demo.ps1 -Profil michelin
#   .\demo.ps1 -NoOpen          sans ouvrir le navigateur (répétition / CI)
param(
    [ValidateSet("csee", "michelin")][string]$Profil = "csee",
    [switch]$NoOpen
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$py = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$env:PYTHONPATH = "src"
$runId = "demo-$Profil"
& $py -m pilotage.cli run --profile $Profil --run-id $runId
if ($LASTEXITCODE -ne 0) { throw "Le run a échoué (code $LASTEXITCODE)" }
if (-not $NoOpen) {
    Start-Process (Join-Path $PSScriptRoot "viz\pipeline.html")
    Start-Process (Join-Path $PSScriptRoot "viz\tracking.html")
    Start-Process (Join-Path $PSScriptRoot "runs\$runId\synthese.html")
}
