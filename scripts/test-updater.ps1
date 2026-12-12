# Test the actual updater script against a disposable copy of the packaged executable.
$ErrorActionPreference = 'Stop'
$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root
$Temp = Join-Path ([System.IO.Path]::GetTempPath()) ('relay-update-test-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $Temp | Out-Null
try {
    $Source = Join-Path $Temp 'download.exe'
    $Target = Join-Path $Temp 'Relay-Studio.exe'
    $Status = Join-Path $Temp 'install-status.json'
    $Script = Join-Path $Temp 'install.ps1'
    $Receipt = Join-Path $Temp 'receipt.json'
    python -c "import sys;sys.path.insert(0,'src/relay_studio');from relay_update import INSTALLER;from pathlib import Path;Path(sys.argv[1]).write_text(INSTALLER,encoding='utf-8-sig')" $Script
    if ($LASTEXITCODE) { throw 'Cannot extract updater script' }
    Copy-Item ./dist/Relay-Studio-3.7.3.exe $Source
    [System.IO.File]::WriteAllText($Target,'previous version')
    $digest = (Get-FileHash $Source -Algorithm SHA256).Hash.ToLowerInvariant()
    $nonce = [guid]::NewGuid().ToString('N')
    & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $Script -Target $Target -Source $Source -Digest $digest -Version '3.7.3' -Nonce $nonce -Status $Status -Receipt $Receipt -SmokeTest
    if ($LASTEXITCODE) { Get-Content $Status; throw 'Updater replacement smoke test failed' }
    if ((Get-FileHash $Target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $digest) { throw 'Target hash mismatch' }
    if (Test-Path $Source) { throw 'Downloaded executable was not cleaned' }
    if (Test-Path ($Target+'.'+$nonce+'.previous')) { throw 'Previous executable was not cleaned' }
    if ((Get-Content $Status -Raw | ConvertFrom-Json).phase -ne 'success') { throw 'Missing success status' }
    # Corrupted download: original must be untouched.
    [System.IO.File]::WriteAllText($Source,'corrupt')
    & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $Script -Target $Target -Source $Source -Digest $digest -Version '3.7.3' -Nonce ([guid]::NewGuid().ToString('N')) -Status $Status -Receipt $Receipt -SmokeTest
    if ($LASTEXITCODE -eq 0) { throw 'Corrupt update was accepted' }
    if ((Get-FileHash $Target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $digest) { throw 'Corrupt update modified target' }
    if ((Get-Content $Status -Raw | ConvertFrom-Json).phase -ne 'error') { throw 'Missing corrupt-update error status' }
    # Valid digest but non-executable replacement: rollback after failed launch.
    $bad = (Get-FileHash $Source -Algorithm SHA256).Hash.ToLowerInvariant()
    & powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $Script -Target $Target -Source $Source -Digest $bad -Version '3.7.3' -Nonce ([guid]::NewGuid().ToString('N')) -Status $Status -Receipt $Receipt -SmokeTest
    if ($LASTEXITCODE -eq 0) { throw 'Invalid executable was accepted' }
    if ((Get-FileHash $Target -Algorithm SHA256).Hash.ToLowerInvariant() -ne $digest) { throw 'Rollback failed' }
    $failure = Get-Content $Status -Raw | ConvertFrom-Json
    if ($failure.phase -ne 'error' -or $failure.message -notmatch 'Previous executable restored') { throw 'Missing rollback confirmation' }
    Write-Output 'Updater transaction, checksum, cleanup and rollback: PASS'
} finally {
    Remove-Item -LiteralPath $Temp -Recurse -Force -ErrorAction SilentlyContinue
}

# The last child process intentionally failed. All assertions above must pass
# before returning success to the GitHub Actions PowerShell wrapper.
exit 0
