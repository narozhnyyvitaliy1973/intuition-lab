# Kiro hook: fast integrity tests after a core module is saved.
. "$PSScriptRoot\_common.ps1"
if (-not (Test-Path $VenvPython)) {
    Write-Host "integrity hook: Python environment missing, run .\scripts\setup.ps1"
    exit 0
}
Push-Location $Root
try {
    & $VenvPython -m pytest tests\architecture tests\unit -q -x -p no:cacheprovider
    $code = $LASTEXITCODE
} finally { Pop-Location }
if ($code -ne 0) { Write-Host "integrity hook: TESTS FAILED - fix before continuing" }
exit $code
