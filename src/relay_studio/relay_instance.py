"""Single-owner lock for the local data directory and encrypted UI rendezvous."""
import json,os,uuid
from pathlib import Path

class InstanceLock:
 def __init__(self,root):
  self.root=Path(root);self.handle=None;self.route=self.root/'instance.dpapi'
 def acquire(self):
  self.root.mkdir(parents=True,exist_ok=True)
  f=(self.root/'instance.lock').open('a+b')
  try:
   if f.tell()==0:f.write(b'\0');f.flush()
   f.seek(0)
   if os.name=='nt':
    import msvcrt
    msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
   else:
    import fcntl
    fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
  except OSError:
   f.close();return False
  self.handle=f;return True
 def publish(self,port,token,pid):
  if not self.handle:return False
  try:
   import win32crypt
   raw=json.dumps({'port':port,'token':token,'pid':pid},separators=(',',':')).encode('utf-8')
   data=win32crypt.CryptProtectData(raw,'Relay Studio local instance',None,None,None,1)
   temp=self.route.with_name(self.route.name+'.'+uuid.uuid4().hex+'.tmp')
   try:temp.write_bytes(data);os.replace(temp,self.route)
   finally:temp.unlink(missing_ok=True)
   return True
  except (ImportError,OSError,ValueError):return False
 def read_route(self):
  try:
   import win32crypt
   row=json.loads(win32crypt.CryptUnprotectData(self.route.read_bytes(),None,None,None,1)[1])
   port,token,pid=row.get('port'),row.get('token'),row.get('pid')
   if type(port) is int and 1<=port<=65535 and isinstance(token,str) and len(token)==32 and all(c in '0123456789abcdef' for c in token) and type(pid) is int and pid>0:return row
  except (ImportError,OSError,ValueError,TypeError,AttributeError):pass
  return None
 def release(self):
  if not self.handle:return
  try:self.route.unlink(missing_ok=True)
  except OSError:pass
  finally:
   f=self.handle;self.handle=None;f.close()
