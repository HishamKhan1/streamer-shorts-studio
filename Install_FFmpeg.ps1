$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if ((Get-Command ffmpeg -ErrorAction SilentlyContinue) -and (Get-Command ffprobe -ErrorAction SilentlyContinue)) {
    Write-Host 'FFmpeg and FFprobe are already available.'
} elseif ((Test-Path '.\ffmpeg\bin\ffmpeg.exe') -and (Test-Path '.\ffmpeg\bin\ffprobe.exe')) {
    Write-Host 'Local FFmpeg is already installed.'
} else {
    $zip = Join-Path $env:TEMP ('streamer-ffmpeg-' + [guid]::NewGuid() + '.zip')
    $temp = Join-Path $env:TEMP ('streamer-ffmpeg-' + [guid]::NewGuid())
    try {
        Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile $zip
        Expand-Archive -LiteralPath $zip -DestinationPath $temp
        $exe = Get-ChildItem -LiteralPath $temp -Recurse -Filter ffmpeg.exe | Select-Object -First 1
        if (-not $exe) { throw 'FFmpeg binary not found in downloaded ZIP.' }
        $dest = Join-Path $PSScriptRoot 'ffmpeg\bin'
        New-Item -ItemType Directory -Force -Path $dest | Out-Null
        Copy-Item -LiteralPath $exe.FullName -Destination $dest -Force
        Copy-Item -LiteralPath (Join-Path $exe.DirectoryName 'ffprobe.exe') -Destination $dest -Force
        & (Join-Path $dest 'ffmpeg.exe') -version | Select-Object -First 1
        Write-Host 'FFmpeg installed locally. Open Launch_Studio.bat.'
    } finally {
        Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
        Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue
    }
}
