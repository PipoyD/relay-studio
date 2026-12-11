$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
$Source = Join-Path $Root 'src/relay_studio'
Copy-Item -LiteralPath (Join-Path $Root 'assets/relay-logo.ico') -Destination $Source -Force
python (Join-Path $Source 'build-premium.py')
if ($LASTEXITCODE) { exit $LASTEXITCODE }
python (Join-Path $Source 'relay_i18n.py')
exit $LASTEXITCODE
