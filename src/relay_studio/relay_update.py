"""Release discovery, verified download and an idle-only Windows restart."""
import hashlib,json,os,re,subprocess,sys,threading,time,urllib.error,urllib.parse,urllib.request,uuid
from pathlib import Path

VERSION = "3.7.2"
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
        self.root=Path(root);self.lock=threading.RLock();self.info=None;self.path=None;self.busy=False;self.checked=0;self.error="";self.state="idle"
    def snapshot(self):
        with self.lock:return {"current":BUILD_LABEL,"version":VERSION,"release":self.info,"state":self.state,"checked":self.checked,"error":self.error,"installable":bool(getattr(sys,"frozen",False) and os.name=="nt")}
    def check(self, channel=None):
        channel = channel if channel in ("stable","test") else DEFAULT_CHANNEL
        with self.lock:
            if self.busy:return self.snapshot()
            self.busy=True;self.state="checking";self.error="";self.info=None;self.path=None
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
                    if dest.is_file() and dest.stat().st_size==info["size"] and checksum(dest)==info["sha256"]:self.path=dest;self.state="ready"
        except Exception as e:
            with self.lock:self.error=str(e);self.state="error";self.checked=time.time()
        finally:
            with self.lock:self.busy=False
        return self.snapshot()
    def download(self):
        with self.lock:
            if self.busy or self.state not in ("available","ready") or not self.info or self.info.get("unverified"):return self.snapshot()
            self.busy=True;self.state="downloading";self.error="";self.path=None;info=dict(self.info)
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
            if total!=info["size"] or h.hexdigest()!=info["sha256"]:raise ValueError("Release checksum mismatch")
            os.replace(partial,dest)
            with self.lock:self.path=dest;self.state="ready"
        except Exception as e:
            with self.lock:self.error=str(e);self.state="error"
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
            script=self.root/("install-"+uuid.uuid4().hex+".ps1")
            script.write_text(INSTALLER,encoding="utf-8-sig")
            subprocess.Popen(["powershell.exe","-NoProfile","-NonInteractive","-ExecutionPolicy","Bypass","-File",str(script),"-Target",str(exe),"-Source",str(stage),"-Digest",digest,"-PidToWait",str(os.getpid())],creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)|getattr(subprocess,"DETACHED_PROCESS",0),close_fds=True)
            self.state="installing"

INSTALLER = r"""param([string]$Target,[string]$Source,[string]$Digest,[int]$PidToWait)
$ErrorActionPreference = 'Stop'
$Backup = $Target + '.previous'
$Next = $Target + '.next'
try {
    if ((Get-FileHash -LiteralPath $Source -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Digest) { throw 'Checksum mismatch' }
    Copy-Item -LiteralPath $Source -Destination $Next -Force
    if ((Get-FileHash -LiteralPath $Next -Algorithm SHA256).Hash.ToLowerInvariant() -ne $Digest) { throw 'Checksum mismatch' }
    Wait-Process -Id $PidToWait -Timeout 45 -ErrorAction SilentlyContinue
    for ($i=0; $i -lt 50; $i++) {
        try { Move-Item -LiteralPath $Target -Destination $Backup -Force; break } catch { Start-Sleep -Milliseconds 400 }
    }
    if (Test-Path -LiteralPath $Target) { throw 'Relay executable is busy' }
    Move-Item -LiteralPath $Next -Destination $Target
    $env:PYINSTALLER_RESET_ENVIRONMENT = '1'
    Start-Process -FilePath $Target
} catch {
    if (!(Test-Path -LiteralPath $Target) -and (Test-Path -LiteralPath $Backup)) { Move-Item -LiteralPath $Backup -Destination $Target }
    if (Test-Path -LiteralPath $Target) { $env:PYINSTALLER_RESET_ENVIRONMENT = '1'; Start-Process -FilePath $Target }
    $_ | Out-File -LiteralPath ($Source + '.error.txt')
}
"""
