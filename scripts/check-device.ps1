# Wait up to ~40 s for the ESP32 (address from .env.local) and report ping + TCP reachability.
$ErrorActionPreference = 'Continue'
$Root = Split-Path -Parent $PSScriptRoot
$line = Get-Content (Join-Path $Root '.env.local') -ErrorAction SilentlyContinue |
    Where-Object { $_ -match '^IL_ESP32_HOST=' } | Select-Object -First 1
if (-not $line) { Write-Host 'IL_ESP32_HOST is not set in .env.local'; exit 3 }
$deviceHost = $line.Split('=', 2)[1].Trim()

$ok = $false
for ($i = 1; $i -le 20 -and -not $ok; $i++) {
    $ok = Test-Connection $deviceHost -Count 1 -Quiet
    if (-not $ok) { Start-Sleep 2 }
}
Write-Host "ping: $ok"
if (-not $ok) {
    Write-Host 'Device not reachable. Devices currently seen on the Wi-Fi network:'
    Get-NetNeighbor -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.State -in 'Reachable', 'Stale', 'Delay' -and $_.IPAddress -notlike '*.255' } |
        Format-Table IPAddress, State -AutoSize | Out-Host
    exit 2
}
$tcp = New-Object System.Net.Sockets.TcpClient
$connected = $tcp.BeginConnect($deviceHost, 12345, $null, $null).AsyncWaitHandle.WaitOne(3000) -and $tcp.Connected
$tcp.Close()
Write-Host "tcp 12345: $connected"
if ($connected) { exit 0 } else { exit 2 }
