$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root
$Source = Join-Path $Root 'src/relay_studio'
& (Join-Path $PSScriptRoot 'prepare.ps1')
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$Icon = Join-Path $Source 'relay-logo.ico'
$VersionFile = Join-Path $Root 'build/version_info.txt'
New-Item -ItemType Directory -Force (Split-Path $VersionFile) | Out-Null
$ExeName = (python (Join-Path $PSScriptRoot 'version_info.py') $VersionFile).Trim()
if ($LASTEXITCODE -or -not $ExeName) { exit 1 }
python -m PyInstaller --noconfirm --onefile --windowed --name "$ExeName" --version-file "$VersionFile" --icon "$Icon" --collect-all customtkinter --add-data "$(Join-Path $Source 'studio.html');." --add-data "$(Join-Path $Source 'studio-en.html');." --add-data "$(Join-Path $Source 'relay_bridge.py');." --add-data "$Icon;." (Join-Path $Source 'studio.py')
exit $LASTEXITCODE
