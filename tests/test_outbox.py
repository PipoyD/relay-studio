import sys,json,time,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
import studio
from relay_outbox import Outbox

class OutboxTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)
  self.out=Outbox(self.path/'outbox')
 def test_restart_keeps_exact_payload_and_state(self):
  c=[{'type':'text','text':'fixture'},{'type':'image','source':{'type':'base64','media_type':'image/png','data':'AAAA'}}]
  mid=self.out.put('session','job',c)
  self.assertEqual(self.out.list()[0]['state'],'unsent')
  self.out.mark_sent(mid)
  reopened=Outbox(self.path/'outbox')
  self.assertEqual(reopened.read(mid,True)[1],c)
  self.assertEqual(reopened.list()[0]['state'],'possibly_sent')
  reopened.remove(mid)
  self.assertEqual(reopened.list(),[])
 def test_replace_only_in_same_session(self):
  mid=self.out.put('a','old',[{'type':'text','text':'one'}])
  with self.assertRaises(ValueError):self.out.put('b','new',[],replace=mid)
  self.assertEqual(self.out.put('a','new',[{'type':'text','text':'two'}],replace=mid),mid)
  self.assertEqual(len(self.out.list()),1)
  self.assertEqual(self.out.read(mid,True)[1][0]['text'],'two')
 def test_reject_traversal(self):
  with self.assertRaises(ValueError):self.out.read('../preferences.json')
 def test_limit_does_not_replace_old_message(self):
  mid=self.out.put('a','job',[{'type':'text','text':'old'}])
  with patch('relay_outbox.MAX_BYTES',50):
   with self.assertRaises(ValueError):self.out.put('a','new',[{'type':'text','text':'new'}],replace=mid)
  self.assertEqual(self.out.read(mid,True)[1][0]['text'],'old')

class Pipe:
 def __init__(self):self.closed=False;self.messages=[]
 def write(self,line):
  if self.closed:raise OSError('closed')
  self.messages.append(json.loads(line))
 def flush(self):pass
 def close(self):self.closed=True

class FakeProcess:
 def __init__(self,script):
  self.stdin=Pipe();self.stderr=[];self.stdout=script(self);self.exited=False;self.terminated=False
 def wait(self,timeout=None):self.exited=True;return 0
 def poll(self):return 0 if self.exited else None
 def terminate(self):self.terminated=True;self.exited=True

def line(o):return json.dumps(o)+'\n'
def assistant(mid,tokens=100):return line({'type':'assistant','message':{'id':mid,'model':'claude-opus-5-5','usage':{'input_tokens':tokens,'output_tokens':10},'content':[{'type':'text','text':'fixture response'}]}})
def result(subtype='success'):return line({'type':'result','subtype':subtype,'is_error':subtype!='success','result':'fixture','usage':{}})

class WorkerTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.out=Outbox(self.path/'outbox')
  self.j=studio.Job({'sid':'fixture','cwd':str(self.path),'mode':'bypassPermissions','budget':5,'model':'claude-opus-5-5','effort':'medium','content':[{'type':'text','text':'initial'}]})
  for name,value in [('PREFS',{}),('OUTBOX',self.out),('JOBS',{self.j.id:self.j}),('MAIL',{}),('AUTO_WAIT',{}),('LEDGER',[]),('LEDGER_PATH',self.path/'usage.jsonl')]:
   self.stack.enter_context(patch.object(studio,name,value))
  self.stack.enter_context(patch.object(studio,'choose_auth',return_value=({'key':'fixture','workspace':'','label':'Test'},None)))
  self.stack.enter_context(patch.object(studio.core,'exe_path',return_value='mock-claude.exe'))
  self.stack.enter_context(patch.object(studio,'persist_mail'))
  self.stack.enter_context(patch.object(studio,'cache_stats',return_value={}))
  # Fixture sessions have no transcript on disk; the --resume pre-check is covered in test_resume_check.py.
  self.stack.enter_context(patch.object(studio,'resume_missing',return_value=None))
 def execute(self,script):
  proc=FakeProcess(script)
  with patch.object(studio.subprocess,'Popen',return_value=proc):self.j.run()
  return proc
 def test_queue_drained_on_success(self):
  def script(proc):
   self.j.submit([{'type':'text','text':'queued'}])
   yield assistant('a');yield result()
   self.assertEqual(self.out.list()[0]['state'],'possibly_sent')
   yield assistant('b');yield result()
  p=self.execute(script)
  self.assertEqual(len(p.stdin.messages),2)
  self.assertTrue(p.stdin.closed)
  self.assertEqual(self.out.list(),[])
  self.assertTrue(self.j.done)
 def test_budget_stop_preserves_unsent_queue(self):
  def script(proc):
   self.j.submit([{'type':'text','text':'queued'}])
   yield assistant('a');yield result('error_max_budget_usd')
  p=self.execute(script)
  self.assertEqual(len(p.stdin.messages),1)
  self.assertTrue(p.stdin.closed)
  self.assertFalse(p.terminated)
  self.assertEqual(self.out.list()[0]['state'],'unsent')
  self.assertTrue(any(e.get('blocked')=='budget' for e in self.j.events))
 def test_loss_after_send_leaves_uncertain(self):
  def script(proc):
   self.j.submit([{'type':'text','text':'queued'}])
   yield assistant('a');yield result()
   raise OSError('simulated transport failure')
  p=self.execute(script)
  self.assertTrue(self.j.done)
  self.assertEqual(self.out.list()[0]['state'],'possibly_sent')
  self.assertTrue(p.stdin.closed)
 def test_forced_message_does_not_dispatch_queue_early(self):
  def script(proc):
   self.j.submit([{'type':'text','text':'force'}],True)
   self.j.submit([{'type':'text','text':'queue'}])
   yield assistant('a');yield result()
   for _ in range(200):
    if len(proc.stdin.messages)>=2:break
    time.sleep(.01)
   self.assertEqual(len(proc.stdin.messages),2)
   yield assistant('b');yield result()
   for _ in range(200):
    if len(proc.stdin.messages)>=3:break
    time.sleep(.01)
   self.assertEqual(len(proc.stdin.messages),3)
   yield assistant('c');yield result()
  p=self.execute(script)
  self.assertEqual(len(p.stdin.messages),3)
  self.assertEqual(self.out.list(),[])
 def test_queued_compact_sent_alone(self):
  def script(proc):
   self.j.submit([{'type':'text','text':'one'}])
   self.j.submit([{'type':'text','text':'/compact keep tests'}])
   self.j.submit([{'type':'text','text':'two'}])
   self.j.submit([{'type':'text','text':'three'}])
   yield assistant('a');yield result()
   yield assistant('b');yield result()
   yield assistant('c');yield result()
   yield assistant('d');yield result()
  p=self.execute(script)
  texts=[[b['text'] for b in m['message']['content'] if b['type']=='text'] for m in p.stdin.messages]
  self.assertEqual(texts[1],['one'])
  self.assertEqual(texts[2],['/compact keep tests'])
  self.assertEqual(texts[3][0],'two');self.assertEqual(texts[3][-1],'three')
  self.assertEqual(len(p.stdin.messages),4)
  self.assertTrue(p.stdin.closed)
 def test_solo_command_detection(self):
  self.assertTrue(studio.solo_command([{'type':'text','text':'/compact'}]))
  self.assertFalse(studio.solo_command([{'type':'text','text':'/compact'},{'type':'image','source':{}}]))
  self.assertFalse(studio.solo_command([{'type':'text','text':'fix /compact'}]))
if __name__=='__main__':unittest.main()
