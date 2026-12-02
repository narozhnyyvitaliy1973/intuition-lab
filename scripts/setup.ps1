# Create the Python environment (backend\.venv) and install the project.
# Usage:  .\scripts\setup.ps1            (backend only)
#         .\scripts\setup.ps1 -Frontend  (also npm install in frontend\)
param([switch]$Frontend)
. "$PSScriptRoot\_common.ps1"

$py = Get-Command py -ErrorAction SilentlyContinue
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating backend\.venv with Python 3.12 ..."
    if ($py) { & py -3.12 -m venv (Join-Path $Root 'backend\.venv') }
    else { & python -m venv (Join-Path $Root 'backend\.venv') }
    if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
}
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -e "$Root\backend[dev,lab]"
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

if ($Frontend) {
    Push-Location (Join-Path $Root 'frontend')
    try { npm install; if ($LASTEXITCODE -ne 0) { throw "npm install failed" } }
    finally { Pop-Location }
}
Write-Host "Setup complete. Next: .\scripts\test.ps1" -ForegroundColor Green
