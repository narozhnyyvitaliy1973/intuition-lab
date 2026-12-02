# Check the real ESP32 and save raw captures to data\validation\ (git-ignored).
#
# One-time preparation:
#   1. .\scripts\setup.ps1
#   2. copy .env.example .env.local   and set IL_ESP32_HOST (address shown on the ESP32 serial console)
#   3. ESP32 powered and connected to the same Wi-Fi network as this computer
#
# Usage:
#   .\scripts\device-check.ps1                 # self-test (1 s) + 10 captures of 6 s
#   .\scripts\device-check.ps1 -Count 20       # more captures for the validation note
#   .\scripts\device-check.ps1 -SelfTestOnly
#
# Exit codes: 0 all captures passed QC, 1 QC failure, 2 device error, 3 configuration error.
param(
    [int]$Count = 10,
    [double]$Seconds = 6.0,
    [double]$Pause = 3.0,
    [switch]$SelfTestOnly
)
. "$PSScriptRoot\_common.ps1"
Assert-Venv

Write-Host "== Step 1: self-test (1 s capture) =="
$code = Invoke-Il device self-test
if ($code -ne 0 -or $SelfTestOnly) { exit $code }

Write-Host ""
Write-Host "== Step 2: $Count capture(s) of $Seconds s =="
$code = Invoke-Il device capture --count $Count --seconds $Seconds --pause $Pause
exit $code
