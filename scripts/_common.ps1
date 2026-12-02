# Shared helpers for Intuition Lab PowerShell scripts.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root 'backend\.venv\Scripts\python.exe'

function Assert-Venv {
    if (-not (Test-Path $VenvPython)) {
        Write-Host "Python environment not found. Run: .\scripts\setup.ps1" -ForegroundColor Yellow
        exit 3
    }
}

function Invoke-Il {
    param([Parameter(ValueFromRemainingArguments = $true)][string[]]$IlArgs)
    Assert-Venv
    # Out-Host keeps program output on screen instead of in the function's return value.
    & $VenvPython -m intuition_lab @IlArgs | Out-Host
    return $LASTEXITCODE
}
