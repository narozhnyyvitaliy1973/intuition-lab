# Run the automated test suite (no hardware needed).
# Usage: .\scripts\test.ps1 [extra pytest args], e.g. .\scripts\test.ps1 tests\unit -q
. "$PSScriptRoot\_common.ps1"
Assert-Venv
Push-Location $Root
try {
    & $VenvPython -m pytest @args
    $code = $LASTEXITCODE
} finally { Pop-Location }
exit $code
