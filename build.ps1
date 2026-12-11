$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
foreach ($name in @('relay-logo.ico','relay-logo.png')) {
    [IO.File]::WriteAllBytes((Join-Path $PWD $name), [Convert]::FromBase64String((Get-Content -Raw "$name.b64")))
}
python -m pip install -r requirements.txt
if ($LASTEXITCODE) { exit $LASTEXITCODE }
python build-premium.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
python relay_i18n.py
if ($LASTEXITCODE) { exit $LASTEXITCODE }
python -m PyInstaller --noconfirm --onefile --windowed --name Relay-Studio --icon relay-logo.ico --collect-all customtkinter --add-data "studio.html;." --add-data "studio-en.html;." --add-data "relay_bridge.py;." --add-data "relay-logo.ico;." studio.py
exit $LASTEXITCODE
