$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
& (Join-Path $PSScriptRoot 'prepare.ps1')
if ($LASTEXITCODE) { exit $LASTEXITCODE }
python (Join-Path $Root 'src/relay_studio/studio.py')
exit $LASTEXITCODE
