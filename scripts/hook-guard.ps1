# Kiro PreToolUse hook: ask for confirmation before writing protected research artifacts.
# Reads the hook JSON from stdin, inspects only path-like fields, and prints a permission decision.
$ErrorActionPreference = 'Stop'
$protected = @(
    '(^|[\\/])showcase-data[\\/]',
    '(^|[\\/])data[\\/]protocols[\\/]',
    '(^|[\\/])data[\\/]models[\\/]',
    '(^|[\\/])storage[\\/]schema',
    '(^|[\\/])_reference([\\/]|$)',
    '(^|[\\/])\.gitignore$',
    '(^|[\\/])hardware[\\/]firmware[\\/]'
)
$pathKeys = @('path', 'targetFile', 'sourcePath', 'destinationPath', 'file', 'filePath')

function Get-Paths($node) {
    if ($null -eq $node) { return }
    if ($node -is [System.Collections.IEnumerable] -and $node -isnot [string]) {
        foreach ($item in $node) { Get-Paths $item }
        return
    }
    if ($node -is [pscustomobject]) {
        foreach ($prop in $node.PSObject.Properties) {
            if ($pathKeys -contains $prop.Name -and $prop.Value -is [string]) { $prop.Value }
            else { Get-Paths $prop.Value }
        }
    }
}

$raw = [Console]::In.ReadToEnd()
if ([string]::IsNullOrWhiteSpace($raw)) { exit 0 }
try { $data = $raw | ConvertFrom-Json } catch { exit 0 }

$hits = @(Get-Paths $data | Where-Object { $p = $_; $protected | Where-Object { $p -match $_ } })
if ($hits.Count -gt 0) {
    $reason = "Protected research artifact: $($hits[0]). Confirm that this change is intended " +
        "(locked protocol, frozen model, schema/triggers, published data, firmware or reference material)."
    $decision = @{ hookSpecificOutput = @{ permissionDecision = 'ask'; permissionDecisionReason = $reason } }
    $decision | ConvertTo-Json -Compress -Depth 4
}
exit 0
