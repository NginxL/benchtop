# Build Benchtop for Windows: a PyInstaller app folder, then BenchtopSetup.exe with Inno Setup.
#   Requires: Python 3.11+, Inno Setup 6 (choco install innosetup)
#   Run from anywhere:  powershell -ExecutionPolicy Bypass -File installers\windows\build.ps1
$ErrorActionPreference = "Stop"
$Root = Resolve-Path "$PSScriptRoot\..\.."
Set-Location $Root

python -m venv .build-venv
& .build-venv\Scripts\python -m pip install -q -U pip pyinstaller "pywebview>=5" "faster-whisper>=1.0"

New-Item -ItemType Directory -Force build\ffmpeg | Out-Null
if (-not (Test-Path build\ffmpeg\ffmpeg.exe)) {
  $zip = "build\ffmpeg\ffmpeg.zip"
  Invoke-WebRequest "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip" -OutFile $zip
  Expand-Archive $zip -DestinationPath build\ffmpeg\x -Force
  Get-ChildItem build\ffmpeg\x -Recurse -Include ffmpeg.exe,ffprobe.exe | Copy-Item -Destination build\ffmpeg
}

& .build-venv\Scripts\pyinstaller installers\benchtop.spec --noconfirm --distpath dist --workpath build\pyi

$version = & .build-venv\Scripts\python -c "import benchtop; print(benchtop.__version__)"
$iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
& $iscc "/DAppVersion=$version" installers\windows\Benchtop.iss
Write-Host "Done: dist\BenchtopSetup-$version.exe"
