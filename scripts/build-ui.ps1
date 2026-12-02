# Build the laboratory user interface (frontend\dist\lab). Prints only the last lines.
$Root = Split-Path -Parent $PSScriptRoot
Push-Location (Join-Path $Root 'frontend')
try {
    $out = npm run build:lab 2>&1
    $code = $LASTEXITCODE
    $out | Select-Object -Last 8 | Out-Host
} finally { Pop-Location }
exit $code
