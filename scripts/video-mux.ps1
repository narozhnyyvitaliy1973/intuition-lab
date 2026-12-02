# Puts every narration WAV at the start of its scene (marks.json) and writes an MP4 for YouTube.
param(
    [string]$Video = "$env:USERPROFILE\Desktop\IntuitionLab-video\intuition-lab-demo.webm",
    [string]$Voice = "$env:TEMP\il-voice",
    [string]$Ffmpeg = (Get-ChildItem "$env:LOCALAPPDATA\IntuitionLab-tools" -Recurse -Filter ffmpeg.exe | Select-Object -First 1).FullName,
    [double]$Lead = 0.3
)
$dir = Split-Path $Video
$marks = Get-Content (Join-Path $dir 'marks.json') -Raw | ConvertFrom-Json
$names = $marks.PSObject.Properties.Name | Where-Object { $_ -ne 'end' -and (Test-Path (Join-Path $Voice "$_.wav")) }
$inputs = @('-y', '-hide_banner', '-loglevel', 'error', '-i', $Video)
$filters = @()
$i = 1
foreach ($n in $names) {
    $inputs += @('-i', (Join-Path $Voice "$n.wav"))
    $ms = [int](($marks.$n + $Lead) * 1000)
    $filters += "[$i`:a]adelay=$ms|$ms[a$i]"
    $i++
}
$mix = ((1..($i - 1)) | ForEach-Object { "[a$_]" }) -join ''
$filter = ($filters -join ';') + ";$mix" + "amix=inputs=$($i - 1):normalize=0,volume=1.3,alimiter=limit=0.9[a]"
$out = Join-Path $dir 'intuition-lab-demo.mp4'
& $Ffmpeg @inputs -filter_complex $filter -map 0:v -map '[a]' -c:v libx264 -preset medium -crf 20 -pix_fmt yuv420p -c:a aac -b:a 160k $out
if ($LASTEXITCODE -ne 0) { throw "ffmpeg failed" }
"written: $out"
& $Ffmpeg -hide_banner -i $out 2>&1 | Select-String 'Duration|Stream'
