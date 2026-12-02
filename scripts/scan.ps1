# Repository safety scan (secrets, addresses, forbidden files, .gitignore rules).
# Prints file:line: rule only, never the matched text.
. "$PSScriptRoot\_common.ps1"
$code = Invoke-Il scan-secrets --root $Root
exit $code
