"""Release discovery, verified download and an idle-only Windows restart."""
import ctypes,hashlib,json,os,re,subprocess,sys,threading,time,urllib.error,urllib.parse,urllib.request,uuid
from pathlib import Path

VERSION = "3.7.3"
REPO = "PipoyD/relay-studio"
API = "https://api.github.com/repos/" + REPO + "/releases"
MAX_BYTES = 180 * 1024 * 1024
HEADERS = {"User-Agent": "Relay-Studio/" + VERSION, "Accept": "application/vnd.github+json"}
_SEMVER = re.compile(r"v?(\d+)\.(\d+)(?:\.(\d+))?(?:-rc\.?(\d+))?", re.I)

def version_tuple(tag):
    """(major, minor, patch, final, rc): a release candidate sorts before its final version."""
    m = _SEMVER.fullmatch(str(tag or "").strip())
    if not m:return None
    a,b,c,rc = m.groups()
    return (int(a),int(b),int(c or 0),0 if rc else 1,int(rc or 0))

def version_label(version):
    v = version_tuple(version)
    if not v:return str(version)
    return "%d.%d.%d" % v[:3] + ("" if v[3] else " RC%d" % v[4])

def exe_name(version):
    """Readable executable name, e.g. Relay-Studio-3.7.0-RC8.exe."""
    return "Relay-Studio-" + version_label(version).replace(" ","-") + ".exe"

BUILD_LABEL = version_label(VERSION)
EXE_NAME = exe_name(VERSION)
DEFAULT_CHANNEL = "stable" if version_tuple(VERSION)[3] else "test"

def select_release(data, channel="stable"):
    v = version_tuple(data.get("tag_name"))
    if not v or v <= version_tuple(VERSION) or data.get("draft"):
        return None
    if (data.get("prerelease") or not v[3]) and channel != "test":
        return None
    tag = data["tag_name"]
    names = {"Relay-Studio.exe", "Relay-Studio-" + tag.lstrip("v") + ".exe", exe_name(tag)}
    for asset in data.get("assets", []):
        digest = str(asset.get("digest", ""))
        url = str(asset.get("browser_download_url", ""))
        size = asset.get("size")
        expected = "https://github.com/" + REPO + "/releases/download/" + tag + "/" + str(asset.get("name"))
        if asset.get("name") in names and url == expected and re.fullmatch(r"sha256:[0-9a-f]{64}", digest) and isinstance(size,int) and 0 < size <= MAX_BYTES:
            return {"version": tag.lstrip("v"), "label": version_label(tag), "notes": str(data.get("body") or "")[:4000], "url":url,"sha256":digest[7:],"size":size,"page":"https://github.com/"+REPO+"/releases/tag/"+tag}
    return {"version":tag.lstrip("v"),"label":version_label(tag),"notes":str(data.get("body") or "")[:4000],"page":"https://github.com/"+REPO+"/releases/tag/"+tag,"unverified":True}

def best_release(items, channel="stable"):
    """Newest acceptable release from the GitHub releases list."""
    found = [(version_tuple(d.get("tag_name")), r) for d in items if isinstance(d,dict) for r in [select_release(d, channel)] if r]
    return max(found, key=lambda x: x[0])[1] if found else None

def checksum(path):
    with Path(path).open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

class Updates:
    def __init__(self,root):
        self.root=Path(root);self.lock=threading.RLock();self.info=None;self.path=None;self.busy=False;self.checked=0;self.error="";self.state="idle";self.downloaded=0
    def snapshot(self):
        with self.lock:
            frozen=bool(getattr(sys,"frozen",False) and os.name=="nt")
            last=None
            try:
                last=json.loads((self.root/"install-status.json").read_text(encoding="utf-8-sig"))
            except (OSError,ValueError):pass
            return {"current":BUILD_LABEL,"version":VERSION,"release":self.info,"state":self.state,"checked":self.checked,"error":self.error,"installable":frozen,"install_path":str(Path(sys.executable).resolve()) if frozen else None,"download_path":str(self.path) if self.path else None,"cache_path":str(self.root),"downloaded":self.downloaded,"total":self.info.get("size",0) if self.info else 0,"last_install":last}
    def check(self, channel=None):
        channel = channel if channel in ("stable","test") else DEFAULT_CHANNEL
        with self.lock:
            if self.busy:return self.snapshot()
            self.busy=True;self.state="checking";self.error="";self.info=None;self.path=None;self.downloaded=0
        try:
            try:
                with urllib.request.urlopen(urllib.request.Request(API+"?per_page=20",headers={**HEADERS,"Cache-Control":"no-cache"}),timeout=15) as r:data=json.loads(r.read(4_000_000))
                info=best_release(data if isinstance(data,list) else [], channel)
            except urllib.error.HTTPError as e:
                if e.code!=404:raise
                info=None
            with self.lock:
                self.info=info;self.path=None;self.checked=time.time();self.state="available" if info else "current"
                if info and not info.get("unverified"):
                    dest=self.root/("relay-"+info["version"]+".exe")
                    if dest.is_file() and dest.stat().st_size==info["size"] and checksum(dest)==info["sha256"]:self.path=dest;self.state="ready";self.downloaded=info["size"]
        except Exception as e:
            with self.lock:self.error=f"{type(e).__name__}: {e}";self.state="error";self.checked=time.time()
        finally:
            with self.lock:self.busy=False
        return self.snapshot()
    def download(self):
        with self.lock:
            if self.busy or self.state not in ("available","ready") or not self.info or self.info.get("unverified"):return self.snapshot()
            self.busy=True;self.state="downloading";self.error="";self.path=None;self.downloaded=0;info=dict(self.info)
        partial=None
        try:
            self.root.mkdir(parents=True,exist_ok=True);dest=self.root/("relay-"+info["version"]+".exe");partial=dest.with_suffix("."+uuid.uuid4().hex+".part")
            with urllib.request.urlopen(urllib.request.Request(info["url"],headers={"User-Agent":HEADERS["User-Agent"]}),timeout=30) as r,partial.open("wb") as f:
                u=urllib.parse.urlparse(r.geturl());host=u.hostname or ""
                if u.scheme!="https" or not (host=="github.com" or host.endswith(".githubusercontent.com")):raise ValueError("Invalid release download host")
                total=0;h=hashlib.sha256()
                while chunk:=r.read(1024*1024):
                    total+=len(chunk)
                    if total>info["size"]:raise ValueError("Release size mismatch")
                    f.write(chunk);h.update(chunk)
                    with self.lock:self.downloaded=total
            if total!=info["size"] or h.hexdigest()!=info["sha256"]:raise ValueError("Release checksum mismatch")
            os.replace(partial,dest)
            with self.lock:self.path=dest;self.state="ready";self.downloaded=total
        except Exception as e:
            with self.lock:self.error=f"{type(e).__name__}: {e}";self.state="error"
        finally:
            if partial and partial.exists():partial.unlink()
            with self.lock:self.busy=False
        return self.snapshot()
    def start_apply(self, expected_version=None):
        with self.lock:
            if not getattr(sys,"frozen",False) or os.name!="nt":raise ValueError("Install updates from a packaged Windows build.")
            if self.state!="ready" or not self.path or not self.info or checksum(self.path)!=self.info.get("sha256"):raise ValueError("No verified update ready.")
            if expected_version is not None and expected_version != self.info["version"]:raise ValueError("The available update has changed. Check again before installing.")
            if version_tuple(self.info["version"]) is None or version_tuple(self.info["version"]) <= version_tuple(VERSION):raise ValueError("Refusing to install an older or identical version.")
            exe=Path(sys.executable).resolve();stage=self.path.resolve();digest=self.info["sha256"]
            nonce=uuid.uuid4().hex
            script=self.root/("install-"+nonce+".ps1")
            status=self.root/"install-status.json"
            receipt=self.root/("started-"+nonce+".json")
            script.write_text(INSTALLER,encoding="utf-8-sig")
            status.write_text(json.dumps({"phase":"starting","percent":0,"target":str(exe),"version":self.info["version"],"message":"Starting Windows updater"}),encoding="utf-8")
            env={k:v for k,v in os.environ.items() if not k.startswith("_PYI_") and k not in ("_MEIPASS2","PYTHONHOME","PYTHONPATH")}
            env["PYINSTALLER_RESET_ENVIRONMENT"]="1"
            powershell=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
            args=[str(powershell),"-NoProfile","-NonInteractive","-STA","-ExecutionPolicy","Bypass","-File",str(script),"-Target",str(exe),"-Source",str(stage),"-Digest",digest,"-PidToWait",str(os.getpid()),"-Version",self.info["version"],"-Nonce",nonce,"-Status",str(status),"-Receipt",str(receipt)]
            try:
                # A frozen application's private DLL directory can break external system programs.
                dll=ctypes.windll.kernel32
                dll.SetDllDirectoryW(None)
                try:subprocess.Popen(args,env=env,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),close_fds=True,cwd=str(self.root))
                finally:dll.SetDllDirectoryW(str(getattr(sys,"_MEIPASS","")) or None)
            except Exception as e:
                self.error=f"Cannot launch Windows updater: {type(e).__name__}: {e}";self.state="error"
                status.write_text(json.dumps({"phase":"error","percent":0,"target":str(exe),"version":self.info["version"],"message":self.error}),encoding="utf-8")
                raise
            self.state="installing";self.busy=True

    def acknowledge_start(self):
        """Only acknowledge a restart of this exact build, in our own update directory."""
        nonce=os.environ.pop("RELAY_UPDATE_NONCE","")
        expected=os.environ.pop("RELAY_UPDATE_VERSION","")
        if not re.fullmatch(r"[a-f0-9]{32}",nonce) or expected!=VERSION:return False
        path=self.root/("started-"+nonce+".json")
        try:
            self.root.mkdir(parents=True,exist_ok=True)
            tmp=path.with_suffix(".tmp")
            tmp.write_text(json.dumps({"version":VERSION,"path":str(Path(sys.executable).resolve())}),encoding="utf-8")
            os.replace(tmp,path)
            return True
        except OSError:return False

INSTALLER = r"""param(
 [Parameter(Mandatory=$true)][string]$Target,
 [Parameter(Mandatory=$true)][string]$Source,
 [Parameter(Mandatory=$true)][string]$Digest,
 [int]$PidToWait=0,[string]$Version,[string]$Nonce,[string]$Status,[string]$Receipt,
 [switch]$SmokeTest
)
$ErrorActionPreference = 'Stop'
$Backup = $Target + '.' + $Nonce + '.previous'
$Next = $Target + '.' + $Nonce + '.next'
$Moved = $false
$Launched = $false
$Form = $null
$Bar = $null
$Label = $null
$Log = $Status + '.log'
function Report([string]$Phase,[int]$Percent,[string]$Message) {
    $row = @{phase=$Phase;percent=$Percent;message=$Message;target=$Target;version=$Version}
    $temp = $Status + '.' + $Nonce + '.tmp'
    $row | ConvertTo-Json -Compress | Set-Content -LiteralPath $temp -Encoding UTF8
    Move-Item -LiteralPath $temp -Destination $Status -Force
    Add-Content -LiteralPath $Log -Value ("{0:o} [{1}] {2}" -f (Get-Date),$Phase,$Message) -Encoding UTF8
    if ($Form) {
        $Bar.Value = $Percent
        $Label.Text = $Message
        [System.Windows.Forms.Application]::DoEvents()
    }
}
try {
    if (!$SmokeTest) {
        try {
            Add-Type -AssemblyName System.Windows.Forms
            Add-Type -AssemblyName System.Drawing
            $Form = New-Object System.Windows.Forms.Form
            $Form.Text = "Relay Studio - $Version"
            $Form.Size = New-Object System.Drawing.Size(490,160)
            $Form.StartPosition = 'CenterScreen'
            $Form.FormBorderStyle = 'FixedDialog'
            $Form.ControlBox = $false
            $Label = New-Object System.Windows.Forms.Label
            $Label.Location = New-Object System.Drawing.Point(18,18)
            $Label.Size = New-Object System.Drawing.Size(440,48)
            $Bar = New-Object System.Windows.Forms.ProgressBar
            $Bar.Location = New-Object System.Drawing.Point(18,76)
            $Bar.Size = New-Object System.Drawing.Size(440,22)
            $Form.Controls.Add($Label); $Form.Controls.Add($Bar); $Form.Show()
        } catch { $Form = $null }
    }
    Report 'verifying' 10 'Verifying downloaded executable (SHA-256)...'
    if ($Nonce -notmatch '^[a-f0-9]{32}$') { throw 'Invalid update transaction identifier' }
    if ((Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Digest) { throw 'Downloaded executable checksum mismatch' }
    if (!(Test-Path -LiteralPath $Target -PathType Leaf)) { throw "Installed executable not found: $Target" }
    if ((Test-Path -LiteralPath $Backup) -or (Test-Path -LiteralPath $Next)) { throw 'Update transaction files already exist' }
    Report 'preparing' 25 'Preparing replacement in the installation folder...'
    Copy-Item -LiteralPath $Source -Destination $Next
    if ((Get-FileHash -LiteralPath $Next -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Digest) { throw 'Staged executable checksum mismatch' }
    Report 'waiting' 40 'Waiting for the previous Relay process to exit...'
    if ($PidToWait -gt 0) {
        $deadline = (Get-Date).AddSeconds(60)
        while (Get-Process -Id $PidToWait -ErrorAction SilentlyContinue) {
            if ((Get-Date) -ge $deadline) { throw "Previous Relay process did not exit (PID $PidToWait)" }
            if ($Form) { [System.Windows.Forms.Application]::DoEvents() }
            Start-Sleep -Milliseconds 250
        }
    }
    Report 'replacing' 60 'Replacing the old executable...'
    $deadline = (Get-Date).AddSeconds(30)
    while (!$Moved) {
        try { Move-Item -LiteralPath $Target -Destination $Backup -ErrorAction Stop; $Moved = $true }
        catch {
            if ((Get-Date) -ge $deadline) { throw "Cannot replace installed executable: $($_.Exception.Message)" }
            if ($Form) { [System.Windows.Forms.Application]::DoEvents() }
            Start-Sleep -Milliseconds 400
        }
    }
    Move-Item -LiteralPath $Next -Destination $Target
    Report 'restarting' 80 'Launching and checking the new version...'
    $env:PYINSTALLER_RESET_ENVIRONMENT = '1'
    $env:RELAY_UPDATE_NONCE = $Nonce
    $env:RELAY_UPDATE_VERSION = $Version
    if ($SmokeTest) {
        $p = Start-Process -FilePath $Target -ArgumentList '--self-test' -Wait -PassThru
        if ($p.ExitCode -ne 0) { throw "Packaged executable self-test failed: $($p.ExitCode)" }
    } else {
        $p = Start-Process -FilePath $Target -PassThru
        $Launched = $true
        $deadline = (Get-Date).AddSeconds(90)
        while (!(Test-Path -LiteralPath $Receipt)) {
            if ($p.HasExited) { $Launched = $false; throw "New Relay process exited before startup confirmation (exit $($p.ExitCode))" }
            if ((Get-Date) -ge $deadline) { throw 'New Relay startup not confirmed; backup retained for recovery' }
            if ($Form) { [System.Windows.Forms.Application]::DoEvents() }
            Start-Sleep -Milliseconds 250
        }
        $ack = Get-Content -LiteralPath $Receipt -Raw | ConvertFrom-Json
        if ($ack.version -ne $Version -or $ack.path -ne $Target) { throw 'New executable startup confirmation does not match the installed version or path' }
    }
    Report 'cleanup' 95 'Removing the previous executable and temporary download...'
    Remove-Item -LiteralPath $Backup -ErrorAction Stop
    $Moved = $false
    try { Remove-Item -LiteralPath $Source -ErrorAction Stop } catch { Add-Content -LiteralPath $Log -Value "Cache cleanup: $($_.Exception.Message)" }
    if (Test-Path -LiteralPath $Receipt) { Remove-Item -LiteralPath $Receipt -ErrorAction SilentlyContinue }
    Report 'success' 100 "Relay Studio $Version installed: $Target"
    exit 0
} catch {
    $reason = $_.Exception.Message
    try {
        if ($Moved -and !$Launched) {
            if (Test-Path -LiteralPath $Target) { Remove-Item -LiteralPath $Target -Force }
            Move-Item -LiteralPath $Backup -Destination $Target
            $reason += ' | Previous executable restored.'
        } elseif ($Moved) { $reason += " | Backup: $Backup" }
        if (Test-Path -LiteralPath $Next) { Remove-Item -LiteralPath $Next -Force }
    } catch { $reason += " | Recovery failed: $($_.Exception.Message). Backup: $Backup" }
    try { Report 'error' 0 $reason } catch {}
    if (!$SmokeTest) {
        try { Add-Type -AssemblyName System.Windows.Forms; [void][System.Windows.Forms.MessageBox]::Show($reason + [Environment]::NewLine + "Log: $Log",'Relay Studio update failed') } catch {}
    }
    exit 1
} finally {
    if ($Form) { $Form.Close(); $Form.Dispose() }
}
"""
