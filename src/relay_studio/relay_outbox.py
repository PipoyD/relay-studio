"""Durable user-message recovery; never retries a potentially delivered message."""
import json,os,uuid,time
from pathlib import Path
from threading import RLock

MAX_ITEMS=100
MAX_BYTES=250_000_000

class Outbox:
 def __init__(self,root):
  self.root=Path(root);self.lock=RLock()
 def path(self,mid):
  if not isinstance(mid,str) or len(mid)!=32 or any(c not in '0123456789abcdef' for c in mid):raise ValueError('Invalid recovery ID.')
  return self.root/(mid+'.jsonl')
 def read(self,mid,include_content=False):
  p=self.path(mid)
  try:
   with p.open('rb') as f:
    meta=json.loads(f.readline(8192))
    if include_content:return meta,json.loads(f.readline())
    return meta
  except (OSError,ValueError,TypeError):return None
 def _write(self,meta,content):
  self.root.mkdir(parents=True,exist_ok=True)
  target=self.path(meta['id']);temp=target.with_name(target.name+'.'+uuid.uuid4().hex+'.tmp')
  try:
   with temp.open('wb') as f:
    f.write(json.dumps(meta,ensure_ascii=False,separators=(',',':')).encode('utf-8')+b'\n')
    f.write(json.dumps(content,ensure_ascii=False,separators=(',',':')).encode('utf-8')+b'\n')
    f.flush();os.fsync(f.fileno())
   os.replace(temp,target)
  finally:
   if temp.exists():temp.unlink()
 def list(self,sid=None):
  with self.lock:
   rows=[]
   for p in self.root.glob('*.jsonl'):
    try:r=self.read(p.stem)
    except ValueError:continue
    if isinstance(r,dict) and (sid is None or r.get('sid')==sid):rows.append(r)
   return sorted(rows,key=lambda x:x.get('time',0))
 def put(self,sid,job,content,replace=None):
  with self.lock:
   if replace:
    old=self.read(replace)
    if not old or old.get('sid')!=sid:raise ValueError('Recovery message not found in this session.')
   files=list(self.root.glob('*.jsonl'))
   if (not replace and len(files)>=MAX_ITEMS) or sum(p.stat().st_size for p in files if p.stem!=replace)+len(json.dumps(content,ensure_ascii=False,separators=(',',':')).encode('utf-8'))+8192>MAX_BYTES:raise ValueError('Recovery storage full. Resolve saved messages first.')
   mid=replace or uuid.uuid4().hex
   preview=' '.join(str(x.get('text',''))[:180] for x in content if isinstance(x,dict) and x.get('type')=='text')[:180]
   meta={'id':mid,'sid':sid,'job':job,'time':time.time(),'state':'unsent','preview':preview,'images':sum(isinstance(x,dict) and x.get('type')=='image' for x in content)}
   self._write(meta,content)
   return mid
 def mark_sent(self,mid):
  with self.lock:
   got=self.read(mid,True)
   if not got:raise ValueError('Recovery message unavailable.')
   meta,content=got;meta['state']='possibly_sent';self._write(meta,content)
 def remove(self,mid):
  with self.lock:
   self.path(mid).unlink(missing_ok=True)
