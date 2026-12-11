"""Local resource policies; never alter model selection, API context or system-wide settings."""
import os,subprocess,time,threading

PROFILES={
 'eco':{'priority':'below','idle_ms':8000,'hidden_ms':20000,'active_ms':1800,'hidden_active_ms':3000},
 'balanced':{'priority':'normal','idle_ms':4000,'hidden_ms':15000,'active_ms':1000,'hidden_active_ms':2000},
 'performance':{'priority':'normal','idle_ms':3000,'hidden_ms':8000,'active_ms':750,'hidden_active_ms':1200},
}

def profile(name):return PROFILES.get(name,PROFILES['balanced'])

def parallel_limit(prefs):
 requested=max(1,int(prefs.get('maxParallel',8)))
 return min(requested,32)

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

def descendants(parents,roots):
 """Return the process IDs rooted at local jobs, never the full desktop."""
 children={}
 for pid,ppid in parents.items():children.setdefault(ppid,[]).append(pid)
 seen=set();todo=list(roots)
 while todo:
  pid=todo.pop()
  if pid in seen or pid<=0:continue
  seen.add(pid);todo.extend(children.get(pid,()))
 return seen

def windows_parents():
 import ctypes
 from ctypes import wintypes as w
 class Entry(ctypes.Structure):
  _fields_=[('size',w.DWORD),('usage',w.DWORD),('pid',w.DWORD),('heap',ctypes.c_size_t),('module',w.DWORD),('threads',w.DWORD),('parent',w.DWORD),('priority',w.LONG),('flags',w.DWORD),('exe',w.WCHAR*260)]
 k=ctypes.WinDLL('kernel32',use_last_error=True)
 k.CreateToolhelp32Snapshot.argtypes=[w.DWORD,w.DWORD];k.CreateToolhelp32Snapshot.restype=w.HANDLE
 k.Process32FirstW.argtypes=[w.HANDLE,ctypes.POINTER(Entry)];k.Process32FirstW.restype=w.BOOL
 k.Process32NextW.argtypes=[w.HANDLE,ctypes.POINTER(Entry)];k.Process32NextW.restype=w.BOOL
 k.CloseHandle.argtypes=[w.HANDLE];k.CloseHandle.restype=w.BOOL
 h=k.CreateToolhelp32Snapshot(2,0)
 if h==ctypes.c_void_p(-1).value:raise OSError('Process snapshot unavailable')
 try:
  e=Entry();e.size=ctypes.sizeof(e);rows={};ok=k.Process32FirstW(h,ctypes.byref(e))
  while ok:
   rows[int(e.pid)]=int(e.parent);ok=k.Process32NextW(h,ctypes.byref(e))
  return rows
 finally:k.CloseHandle(h)

_AGENT_SAMPLE=None
_AGENT_LOCK=threading.Lock()
def agent_resources(roots):
 """Approximate CPU and summed working sets for live native agent process trees.
 Shared pages can be counted more than once. Browser memory is excluded.
 """
 global _AGENT_SAMPLE
 roots={int(p) for p in roots if isinstance(p,int) and p>0}
 empty={'agent_cpu_percent':0.,'agent_ram_mb':0.,'agent_processes':0,'agent_missing':0}
 if not roots:
  with _AGENT_LOCK:_AGENT_SAMPLE=None
  return empty
 if os.name!='nt':return {**empty,'agent_cpu_percent':None,'agent_ram_mb':None,'agent_missing':len(roots)}
 try:
  import win32api,win32process
  pids=descendants(windows_parents(),roots)
 except (ImportError,OSError,AttributeError):return {**empty,'agent_cpu_percent':None,'agent_ram_mb':None,'agent_missing':len(roots)}
 current={};ram=0;missing=0
 for pid in pids:
  handle=None
  try:
   handle=win32api.OpenProcess(0x0400|0x0010,False,pid)
   t=win32process.GetProcessTimes(handle);memory=win32process.GetProcessMemoryInfo(handle)
   current[(pid,str(t['CreationTime']))]=(t['KernelTime']+t['UserTime'])/1e7
   ram+=memory['WorkingSetSize']
  except (OSError,KeyError,AttributeError):missing+=1
  finally:
   if handle:handle.Close()
 with _AGENT_LOCK:
  now=time.monotonic();pct=None
  if _AGENT_SAMPLE and now-_AGENT_SAMPLE[0]>=.2:
   prev=_AGENT_SAMPLE[1];delta=sum(max(0,v-prev[k]) for k,v in current.items() if k in prev)
   pct=round(100*delta/(now-_AGENT_SAMPLE[0])/max(1,os.cpu_count() or 1),2)
  if not _AGENT_SAMPLE or now-_AGENT_SAMPLE[0]>=.2:_AGENT_SAMPLE=(now,current)
 return {'agent_cpu_percent':pct,'agent_ram_mb':round(ram/1024**2,1) if current else None,'agent_processes':len(current),'agent_missing':missing}
