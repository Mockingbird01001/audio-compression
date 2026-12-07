# Construit l'installateur Windows : dist\audiocomp-<version>-setup.exe
#
#   powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
#
# Prérequis : Python 3.10+ (64 bits) et Inno Setup 6 (https://jrsoftware.org/isdl.php,
# ou : winget install JRSoftware.InnoSetup). ffmpeg et ffprobe sont téléchargés
# automatiquement (builds GPL de BtbN) et livrés dans l'application, sauf si
# -FfmpegDir désigne un dossier qui les contient déjà.
param([string]$FfmpegDir = "")

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Version = (Select-String -Path core.py -Pattern '__version__ = "([^"]+)"').Matches[0].Groups[1].Value
Write-Host "audiocomp $Version"

if (-not $FfmpegDir) {
    $FfmpegDir = Join-Path $Root "build\ffmpeg"
    if (-not (Test-Path (Join-Path $FfmpegDir "ffprobe.exe"))) {
        New-Item -ItemType Directory -Force -Path $FfmpegDir | Out-Null
        $zip = Join-Path $Root "build\ffmpeg.zip"
        $url = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
        Write-Host "Téléchargement de ffmpeg : $url"
        Invoke-WebRequest -Uri $url -OutFile $zip
        $tmp = Join-Path $Root "build\ffmpeg-zip"
        Expand-Archive -Path $zip -DestinationPath $tmp -Force
        Get-ChildItem -Path $tmp -Recurse -Include ffmpeg.exe, ffprobe.exe | Copy-Item -Destination $FfmpegDir
    }
}
foreach ($tool in "ffmpeg.exe", "ffprobe.exe") {
    if (-not (Test-Path (Join-Path $FfmpegDir $tool))) { throw "$tool introuvable dans $FfmpegDir" }
}

python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if ($LASTEXITCODE -ne 0) { throw "pip a échoué" }

$env:AUDIOCOMP_FFMPEG_DIR = (Resolve-Path $FfmpegDir).Path
python -m PyInstaller --noconfirm --clean --distpath dist --workpath build\pyinstaller packaging\audiocomp.spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller a échoué" }

# vérification de l'application construite : compression d'un fichier avec le ffmpeg livré
$check = Join-Path $Root "build\check"
New-Item -ItemType Directory -Force -Path $check | Out-Null
python -c "import numpy as np, wave; t=np.arange(48000)/48000; x=(0.3*np.sin(2*np.pi*440*t)*32767).astype('<i2'); w=wave.open(r'$check\test.wav','wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(x.tobytes()); w.close()"
$p = Start-Process -FilePath dist\audiocomp\audiocomp.exe -ArgumentList "`"$check\test.wav`"", "-f", "mp3", "--no-eval" -Wait -PassThru
if ($p.ExitCode -ne 0 -or -not (Test-Path "$check\test.mp3")) { throw "l'application construite n'a pas pu compresser un fichier" }
Write-Host "Vérification : OK"

$iscc = @(
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $iscc) { throw "Inno Setup 6 introuvable : winget install JRSoftware.InnoSetup" }

$env:AUDIOCOMP_VERSION = $Version
& $iscc packaging\audiocomp.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup a échoué" }
Write-Host "Installateur : dist\audiocomp-$Version-setup.exe"
