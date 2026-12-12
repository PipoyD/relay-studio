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
# Build a console-mode helper so API key and MCP stdio work without system Python.
# A windowed PyInstaller executable has no reliable sys.stdin/sys.stdout on Windows.
python -m PyInstaller --noconfirm --clean --onefile --console --name "relay_bridge_helper" (Join-Path $Source 'relay_bridge.py')
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$Helper = Join-Path $Root 'dist/relay_bridge_helper.exe'
if (!(Test-Path -LiteralPath $Helper)) { throw "Bridge helper build failed" }
python -m PyInstaller --noconfirm --onefile --windowed --name "$ExeName" --version-file "$VersionFile" --icon "$Icon" --collect-all customtkinter --hidden-import relay_setup --add-binary "$Helper;." --add-data "$(Join-Path $Source 'studio.html');." --add-data "$(Join-Path $Source 'studio-en.html');." --add-data "$(Join-Path $Source 'relay_bridge.py');." --add-data "$Icon;." (Join-Path $Source 'studio.py')
exit $LASTEXITCODE
