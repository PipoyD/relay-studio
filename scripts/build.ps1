$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root
$Source = Join-Path $Root 'src/relay_studio'
& (Join-Path $PSScriptRoot 'prepare.ps1')
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$Icon = Join-Path $Source 'relay-logo.ico'
python -m PyInstaller --noconfirm --onefile --windowed --name Relay-Studio --icon "$Icon" --collect-all customtkinter --add-data "$(Join-Path $Source 'studio.html');." --add-data "$(Join-Path $Source 'studio-en.html');." --add-data "$(Join-Path $Source 'relay_bridge.py');." --add-data "$Icon;." (Join-Path $Source 'studio.py')
exit $LASTEXITCODE
