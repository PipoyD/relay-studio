"""Edited messages (truncated transcript fork) and "open with text editor" for chat paths."""
import sys,os,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
import studio
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_security import ServerTests as _Server

class Srv(unittest.TestCase):
 setUp=_Server.setUp;call=_Server.call

OLD='11111111-1111-4111-8111-111111111111'
NEW='22222222-2222-4222-8222-222222222222'

def rec(kind,uid,parent,text=None,**extra):
 r={'type':kind,'uuid':uid,'parentUuid':parent,'sessionId':OLD,**extra}
 if text is not None:r['message']={'role':kind,'content':text if kind=='user' else [{'type':'text','text':text}]}
 return r

class ForkTranscriptTests(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.dir=Path(t.name)
  self.src=self.dir/(OLD+'.jsonl')
  rows=[{'type':'queue-operation','sessionId':OLD},rec('user','u1',None,'first'),rec('assistant','a1','u1','answer one'),
   {'type':'last-prompt','leafUuid':'a1','sessionId':OLD},rec('user','u2','a1','second'),rec('assistant','a2','u2','answer two'),
   {'type':'last-prompt','leafUuid':'a2','sessionId':OLD},rec('user','t1','a2',None,isMeta=True)]
  self.raw='\n'.join(json.dumps(r) for r in rows)+'\n{"type":"user","uuid":"partial'  # torn last line while claude writes
  self.src.write_text(self.raw,encoding='utf-8')
 def read(self,sid):return [json.loads(l) for l in (self.dir/(sid+'.jsonl')).read_text(encoding='utf-8').splitlines()]
 def test_truncates_before_edited_message_in_copy(self):
  self.assertEqual(studio.fork_transcript(self.src,'u2',NEW),2)
  out=self.read(NEW)
  self.assertEqual([r.get('uuid') for r in out],[None,'u1','a1',None])
  self.assertTrue(all(r['sessionId']==NEW for r in out))
  self.assertEqual(out[3]['leafUuid'],'a1')
  self.assertEqual(self.src.read_text(encoding='utf-8'),self.raw)  # original untouched
 def test_pointer_to_removed_message_dropped(self):
  rows=[json.loads(l) for l in self.raw.splitlines()[:-1]]
  rows.insert(3,{'type':'summary','leafUuid':'a2','summary':'later'})
  self.src.write_text('\n'.join(json.dumps(r) for r in rows)+'\n',encoding='utf-8')
  studio.fork_transcript(self.src,'u2',NEW)
  self.assertNotIn('summary',[r['type'] for r in self.read(NEW)])
 def test_first_message_writes_nothing(self):
  self.assertEqual(studio.fork_transcript(self.src,'u1',NEW),0)
  self.assertFalse((self.dir/(NEW+'.jsonl')).exists())
 def test_rejects_unknown_non_user_and_bad_ids(self):
  for uid in ('missing','a1','t1'):
   with self.assertRaises(ValueError,msg=uid):studio.fork_transcript(self.src,uid,NEW)
  for sid in ('../x','x',OLD.upper()+'\\..'):
   with self.assertRaises(ValueError,msg=sid):studio.fork_transcript(self.src,'u2',sid)
  self.assertEqual(sorted(p.name for p in self.dir.iterdir()),[OLD+'.jsonl'])
 def test_never_overwrites_existing_session(self):
  (self.dir/(NEW+'.jsonl')).write_text('keep',encoding='utf-8')
  with self.assertRaises(FileExistsError):studio.fork_transcript(self.src,'u2',NEW)
  self.assertEqual((self.dir/(NEW+'.jsonl')).read_text(encoding='utf-8'),'keep')

class EditRouteTests(Srv):
 def run_body(self,**extra):
  return dict(key='sk-ant-api03-'+'x'*40,mode='manual',budget=1,content=[{'type':'text','text':'edited'}],**extra)
 def test_run_with_edit_from_branches_copy(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);d=Path(t.name);src=d/(OLD+'.jsonl')
  src.write_text('\n'.join(json.dumps(r) for r in [rec('user','u1',None,'first'),rec('assistant','a1','u1','one'),rec('user','u2','a1','second')])+'\n',encoding='utf-8')
  made=[]
  class FakeJob:
   def __init__(s,b):s.body=b;s.id='job1';s.sid=b.get('sid') or NEW;s.model='m';s.effort=None;s.run_mode='manual';s.budget=b['budget'];s.thread=MagicMock();made.append(s)
  tok={'X-Relay-Token':studio.TOKEN}
  with patch.object(studio,'lookup',lambda sid:{'file':str(src)} if sid==OLD else None),patch.object(studio,'resolved_directory',lambda sid,cwd=None:str(d)),\
       patch.object(studio,'Job',FakeJob),patch.object(studio,'remember_session_settings') as remember,patch.object(studio,'OUTBOX') as outbox,patch.object(studio,'admit_budget',lambda v:v):
   outbox.put.return_value='rec1'
   st,body=self.call('POST','/api/run',tok,self.run_body(sid=OLD,edit_from='u2'))
   self.assertEqual(st,200,body);sid=json.loads(body)['sid']
   self.assertNotEqual(sid,OLD);self.assertTrue((d/(sid+'.jsonl')).exists());self.assertNotIn('edit_from',made[0].body)
   self.assertEqual(remember.call_args.kwargs['parent'],OLD)
   self.assertEqual(len(src.read_text(encoding='utf-8').splitlines()),3)
   st,body=self.call('POST','/api/run',tok,self.run_body(sid=OLD,edit_from='u1'))
   self.assertEqual(st,200,body);self.assertIsNone(made[1].body.get('sid'));self.assertEqual(remember.call_args.kwargs['parent'],OLD)
   for bad in (dict(sid=OLD,edit_from='a1'),dict(sid='unknown',edit_from='u2'),dict(sid=OLD,edit_from='u2',fork=True)):
    self.assertEqual(self.call('POST','/api/run',tok,self.run_body(**bad))[0],400,bad)
   self.assertEqual(len(made),2)

class OpenEditTests(Srv):
 def test_text_editor_falls_back_to_notepad(self):
  self.assertTrue(studio.text_editor().lower().endswith('.exe'))
  if os.name!='nt':self.skipTest('Windows only')
  import ctypes
  failing=MagicMock();failing.shlwapi.AssocQueryStringW.return_value=0x80070002  # no association
  with patch.object(ctypes,'windll',failing):self.assertTrue(studio.text_editor().lower().endswith(r'system32\notepad.exe'))
 def test_open_local_edit_uses_argument_list(self):
  if os.name!='nt':self.skipTest('Windows only')
  with tempfile.TemporaryDirectory() as d,patch.object(studio.subprocess,'Popen') as popen,patch.object(studio,'text_editor',return_value=r'C:\Ed\ed.exe'):
   f=Path(d)/'run.ps1';f.write_text('x')
   studio.open_local(f,'edit');self.assertEqual(popen.call_args.args[0],[r'C:\Ed\ed.exe',str(f)]);self.assertNotIn('shell',popen.call_args.kwargs)
   with self.assertRaises(OSError):studio.open_local(Path(d),'edit')
 def test_open_route_edit_mode(self):
  tok={'X-Relay-Token':studio.TOKEN}
  with tempfile.TemporaryDirectory() as d,patch.object(studio,'open_local') as opener:
   root=Path(d);(root/'run.bat').write_text('x');(root/'sub').mkdir()
   st,body=self.call('POST','/api/open',tok,{'path':'run.bat','cwd':d,'mode':'edit'});self.assertEqual(st,200);self.assertEqual(json.loads(body)['action'],'edit')
   st,body=self.call('POST','/api/open',tok,{'path':'run.bat','cwd':d});self.assertEqual(json.loads(body)['action'],'reveal')
   self.assertEqual(self.call('POST','/api/open',tok,{'path':'sub','cwd':d,'mode':'edit'})[0],400)
   self.assertEqual(self.call('POST','/api/open',tok,{'path':'run.bat','cwd':d,'mode':'run'})[0],400)
   self.assertEqual([c.args[1] for c in opener.call_args_list],['edit','reveal'])

class RewindTests(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=Path(t.name);self.src=self.d/(OLD+'.jsonl')
  self.a=self.d/'a.txt';self.b=self.d/'b.txt';self.c=self.d/'c.txt';self.e=self.d/'e.txt'
  self.a.write_bytes(b'one\nTWO\nthree\n');self.b.write_bytes(b'created\n');self.c.write_text('new body',encoding='utf-8');self.e.write_text('user changed',encoding='utf-8')
  res=lambda **t:{'type':'user','uuid':'r'+str(len(rows)),'toolUseResult':t,'sessionId':OLD}
  rows=[rec('user','u1',None,'first'),{'type':'user','uuid':'r0','toolUseResult':{'filePath':str(self.a),'oldString':'zero','newString':'one','replaceAll':False}},rec('user','u2','u1','second')]
  rows+=[{'type':'user','uuid':'r1','toolUseResult':{'filePath':str(self.a),'oldString':'two','newString':'TWO','replaceAll':False}},
   {'type':'user','uuid':'r2','toolUseResult':{'type':'create','filePath':str(self.b),'content':'created\n'}},
   {'type':'user','uuid':'r3','toolUseResult':{'type':'update','filePath':str(self.c),'content':'new body','originalFile':'old body'}},
   {'type':'user','uuid':'r4','toolUseResult':{'type':'create','filePath':str(self.e),'content':'from claude'}},
   {'type':'user','uuid':'r5','toolUseResult':{'filePath':'relative.txt','oldString':'x','newString':'y'}}]
  self.src.write_text('\n'.join(json.dumps(r) for r in rows)+'\n',encoding='utf-8')
 def test_plan_only_after_point_and_conflicts(self):
  plan={Path(p['path']).name:p for p in studio.rewind_plan(self.src,'u2')}
  self.assertEqual(sorted(plan),['a.txt','b.txt','c.txt','e.txt'])
  self.assertTrue(plan['a.txt']['ok']);self.assertEqual(plan['a.txt']['content'],'one\ntwo\nthree\n')
  self.assertEqual(plan['b.txt']['action'],'delete');self.assertTrue(plan['c.txt']['ok']);self.assertFalse(plan['e.txt']['ok'])
  with self.assertRaises(ValueError):studio.rewind_plan(self.src,'r1')
 def test_restore_checks_preview_sha(self):
  plan={Path(p['path']).name:p for p in studio.rewind_plan(self.src,'u2')}
  chosen={plan[n]['path']:plan[n]['sha'] for n in ('a.txt','b.txt','e.txt')};chosen[str(self.c)]='stale'
  done,skipped=studio.rewind_files(self.src,'u2',chosen)
  self.assertEqual(self.a.read_bytes(),b'one\ntwo\nthree\n');self.assertFalse(self.b.exists())
  self.assertEqual(self.c.read_text(encoding='utf-8'),'new body');self.assertEqual(self.e.read_text(encoding='utf-8'),'user changed')
  self.assertEqual(sorted(Path(x).name for x in skipped),['c.txt','e.txt'])

class ExportTests(unittest.TestCase):
 def test_markdown_with_image_files(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);d=Path(t.name);src=d/(OLD+'.jsonl')
  png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg=='
  rows=[{'type':'user','uuid':'u1','message':{'role':'user','content':[{'type':'text','text':'hello'},{'type':'image','source':{'type':'base64','media_type':'image/png','data':png}}]}},
   {'type':'assistant','uuid':'a1','message':{'role':'assistant','content':[{'type':'text','text':'has ``` fence'},{'type':'tool_use','id':'t','name':'Bash','input':{'command':'ls'}}]}},
   {'type':'user','uuid':'x','isSidechain':True,'message':{'role':'user','content':'hidden'}}]
  src.write_text('\n'.join(json.dumps(r) for r in rows)+'\n',encoding='utf-8')
  with patch.object(studio,'lookup',lambda sid:{'file':str(src)} if sid==OLD else None):
   path,n=studio.export_markdown(OLD,'My: chat/1',folder=d);path2,_=studio.export_markdown(OLD,'My: chat/1',folder=d)
   with self.assertRaises(ValueError):studio.export_markdown('nope','x',folder=d)
  md=path.read_text(encoding='utf-8');self.assertEqual(n,1);self.assertNotEqual(path,path2)
  self.assertIn('# My: chat/1',md);self.assertIn('hello',md);self.assertIn('**Outil Bash**',md);self.assertNotIn('hidden',md)
  img=path.with_name(path.stem+'_images')/'image-001.png';self.assertTrue(img.read_bytes().startswith(b'\x89PNG'));self.assertIn(f'({path.stem}_images/image-001.png)'.replace('(','(<').replace(')','>)'),md)
  self.assertNotIn(':',path.name[1:].split(' ')[0])

class SurrogateTests(unittest.TestCase):
 def test_clean_text_recovers_or_replaces(self):
  self.assertEqual(studio.clean_text('caf'+chr(0xdcc3)+chr(0xdca9)),'café')
  self.assertEqual(studio.clean_text('x'+chr(0xdc8f)+'y'),'x'+chr(0xfffd)+'y')
  self.assertEqual(studio.clean_text('a'+chr(0xd800)+'b'),'a?b')
  self.assertEqual(studio.clean_text('déjà ●'),'déjà ●')
 def test_mail_persist_survives_surrogate(self):
  with tempfile.TemporaryDirectory() as d,patch.object(studio,'MAIL_PATH',Path(d)/'mailbox.json'),patch.object(studio,'MAIL',{'s':[{'text':'bad'+chr(0xdc8f)}]}):
   studio.persist_mail();self.assertIn('bad',(Path(d)/'mailbox.json').read_text(encoding='utf-8'))
 def test_stdin_line_never_raises_on_surrogate(self):
  j=studio.Job.__new__(studio.Job);import queue;j.wq=queue.Queue();j.wdead=False;j.wclosed=False;j.proc=object()
  self.assertTrue(j.send({'t':'ok'+chr(0xdc8f)}));line=j.wq.get();line.encode('utf-8');self.assertIn(chr(92)+'udc8f',line)
  j.send({'t':'é'});self.assertIn('é',j.wq.get())

del _Server
if __name__=='__main__':unittest.main()
