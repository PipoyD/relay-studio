"""Local resource policies; never alter model selection, API context or system-wide settings."""
import os,subprocess,time,threading

PROFILES={
 'eco':{'cap':2,'priority':'below','idle_ms':8000,'hidden_ms':20000,'active_ms':1800,'hidden_active_ms':3000},
 'balanced':{'cap':4,'priority':'normal','idle_ms':4000,'hidden_ms':15000,'active_ms':1000,'hidden_active_ms':2000},
 'performance':{'cap':None,'priority':'normal','idle_ms':3000,'hidden_ms':8000,'active_ms':750,'hidden_active_ms':1200},
}

def profile(name):return PROFILES.get(name,PROFILES['balanced'])

def parallel_limit(prefs):
 requested=max(1,int(prefs.get('maxParallel',8)))
 cap=profile(prefs.get('resourceMode'))['cap']
 return min(requested,cap) if cap else requested

def child_flags(name):
 flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
 if os.name=='nt':flags|=getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS' if profile(name)['priority']=='below' else 'NORMAL_PRIORITY_CLASS',0)
 return flags

def apply_backend_priority(name):
 if os.name!='nt':return
 try:
  import win32api,win32process
  win32process.SetPriorityClass(win32api.GetCurrentProcess(),win32process.NORMAL_PRIORITY_CLASS if name=='performance' else win32process.BELOW_NORMAL_PRIORITY_CLASS)
 except (ImportError,OSError,AttributeError):pass

_SAMPLE=None
_LOCK=threading.Lock()
def backend_resources():
 """Only the Relay backend, not Chromium, Claude, the GPU, or external tools."""
 global _SAMPLE
 with _LOCK:
  now=time.monotonic();cpu=time.process_time();pct=None
  if _SAMPLE and now-_SAMPLE[0]>=.2:pct=round(100*(cpu-_SAMPLE[1])/(now-_SAMPLE[0])/max(1,os.cpu_count() or 1),2)
  if not _SAMPLE or now-_SAMPLE[0]>=.2:_SAMPLE=(now,cpu)
  ram=None
  if os.name=='nt':
   try:
    import win32api,win32process
    ram=round(win32process.GetProcessMemoryInfo(win32api.GetCurrentProcess())['WorkingSetSize']/1024**2,1)
   except (ImportError,OSError,KeyError):pass
  return {'cpu_percent':pct,'ram_mb':ram}
