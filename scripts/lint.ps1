# Lint and type-check the backend (ruff + mypy strict).
. "$PSScriptRoot\_common.ps1"
Assert-Venv
Push-Location $Root
try {
    & $VenvPython -m ruff check backend\src tests
    $ruff = $LASTEXITCODE
    Push-Location backend
    try { & $VenvPython -m mypy; $mypy = $LASTEXITCODE } finally { Pop-Location }
} finally { Pop-Location }
if ($ruff -ne 0 -or $mypy -ne 0) { exit 1 }
Write-Host "lint: clean" -ForegroundColor Green
