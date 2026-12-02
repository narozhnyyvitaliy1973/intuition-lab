# Synthesizes the narration lines (docs\video\narration.json) to WAV files with the built-in
# Windows voice and writes their durations to <out>\durations.json for the video recorder.
param([string]$Out = "$env:TEMP\il-voice", [string]$Voice = 'Microsoft Zira Desktop', [int]$Rate = 0)
$Root = Split-Path -Parent $PSScriptRoot
Add-Type -AssemblyName System.Speech
New-Item -ItemType Directory -Force $Out | Out-Null
$lines = Get-Content (Join-Path $Root 'docs\video\narration.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SelectVoice($Voice)
$synth.Rate = $Rate
$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(44100, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$durations = [ordered]@{}
foreach ($p in $lines.PSObject.Properties) {
    $wav = Join-Path $Out "$($p.Name).wav"
    $synth.SetOutputToWaveFile($wav, $fmt)
    $synth.Speak($p.Value)
    $synth.SetOutputToNull()
    $bytes = (Get-Item $wav).Length - 44
    $durations[$p.Name] = [math]::Round($bytes / (44100 * 2), 2)
}
$synth.Dispose()
$durations | ConvertTo-Json | Set-Content (Join-Path $Out 'durations.json') -Encoding UTF8
$durations.GetEnumerator() | ForEach-Object { "{0,-11} {1,6:N2} s" -f $_.Key, $_.Value }
"total speech: {0:N1} s" -f (($durations.Values | Measure-Object -Sum).Sum)
