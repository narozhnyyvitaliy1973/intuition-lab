# Start Intuition Lab (local laboratory) and open it in the browser.
# Usage: .\scripts\start.ps1              (real ESP32, address from .env.local)
#        .\scripts\start.ps1 -Simulated   (software simulation, no hardware)
param([switch]$Simulated, [int]$Port = 8765)
. "$PSScriptRoot\_common.ps1"
if (-not (Test-Path $VenvPython)) { & "$PSScriptRoot\setup.ps1" -Frontend }

$dist = Join-Path $Root 'frontend\dist\lab\lab.html'
$src = Join-Path $Root 'frontend\src'
$newest = (Get-ChildItem $src -Recurse -File | Measure-Object LastWriteTime -Maximum).Maximum
if (-not (Test-Path $dist) -or (Get-Item $dist).LastWriteTime -lt $newest) {
    Write-Host "Building the user interface ..."
    Push-Location (Join-Path $Root 'frontend')
    try {
        if (-not (Test-Path node_modules)) { npm install --no-fund --no-audit }
        npm run build:lab | Out-Host
    } finally { Pop-Location }
}

$source = if ($Simulated) { 'simulated' } else { 'esp32' }
Start-Job -ScriptBlock { param($p) Start-Sleep 2; Start-Process "http://127.0.0.1:$p" } -ArgumentList $Port | Out-Null
& $VenvPython -m intuition_lab serve --source $source --port $Port
