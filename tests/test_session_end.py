import sys,json,time,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import test_outbox as T
from test_outbox import FakeProcess,line,assistant,result
import studio

# Event shapes copied from a real `claude -p --input-format stream-json --replay-user-messages` run (2.1.319, 2026-12-11):
# background Agent/Bash task -> system background_tasks_changed/task_notification, then claude runs a turn on its own.
def replay(content):return line({'type':'user','isReplay':True,'message':{'role':'user','content':content}})
def bg(tasks):return line({'type':'system','subtype':'background_tasks_changed','tasks':tasks})
def notified(tid):return line({'type':'system','subtype':'task_notification','task_id':tid,'status':'completed'})
AGENT={'task_id':'a1','task_type':'local_agent','subagent_type':'general-purpose','description':'wait probe'}
def wait_for(cond,timeout=2):
 end=time.time()+timeout
 while time.time()<end and not cond():time.sleep(.01)
 return cond()

class SessionEndTests(unittest.TestCase):
 setUp=T.WorkerTests.setUp
 def run_procs(self,*scripts):
  procs=[];calls=[]
  def popen(args,**kw):
   calls.append(args);p=FakeProcess(scripts[len(procs)]);procs.append(p);return p
  with patch.object(studio.subprocess,'Popen',side_effect=popen):self.j.run()
  return procs,calls
 def test_background_agent_keeps_stdin_open_and_message_is_delivered(self):
  def script(proc):
   yield replay([{'type':'text','text':'initial'}]);yield bg([AGENT]);yield assistant('a');yield result()
   self.assertFalse(wait_for(lambda:proc.stdin.closed,.2),'stdin closed while a background agent runs')
   self.assertEqual(self.j.bg_tasks[0]['type'],'local_agent')
   self.assertTrue(any(e['type']=='background_wait' for e in self.j.events))
   ret=self.j.submit([{'type':'text','text':'pendant agent'}])
   self.assertEqual(ret['state'],'sent')
   self.assertTrue(wait_for(lambda:len(proc.stdin.messages)==2))
   yield replay([{'type':'text','text':'pendant agent'}]);yield assistant('b');yield result()
   self.assertFalse(wait_for(lambda:proc.stdin.closed,.2))
   # Agent ends: claude runs the notification turn by itself (no replay), then nothing is pending.
   yield notified('a1');yield bg([]);yield assistant('c');yield result()
   self.assertTrue(wait_for(lambda:proc.stdin.closed))
  procs,_=self.run_procs(script)
  self.assertTrue(self.j.done);self.assertEqual(len(procs),1)
  self.assertEqual(self.out.list(),[])
  self.assertEqual(sum(e['type']=='done' for e in self.j.events),1)
 def test_autonomous_turn_does_not_consume_user_message(self):
  def script(proc):
   yield replay([{'type':'text','text':'initial'}]);yield bg([AGENT]);yield assistant('a');yield result()
   self.j.submit([{'type':'text','text':'B'}])
   self.assertTrue(wait_for(lambda:len(proc.stdin.messages)==2))
   # notification turn finishes before B is echoed: B is still owed a turn, stdin must stay open
   yield notified('a1');yield bg([]);yield assistant('c');yield result()
   self.assertEqual(self.j.inflight,1)
   self.assertFalse(wait_for(lambda:proc.stdin.closed,.2))
   self.assertEqual(len(self.out.list()),1)
   yield replay([{'type':'text','text':'B'}]);yield assistant('d');yield result()
   self.assertTrue(wait_for(lambda:proc.stdin.closed))
  self.run_procs(script)
  self.assertEqual(self.out.list(),[])
 def test_message_while_closing_resumes_same_session_in_order(self):
  def first(proc):
   yield replay([{'type':'text','text':'initial'}]);yield assistant('a');yield result()
   self.assertTrue(wait_for(lambda:proc.stdin.closed))
   r1=self.j.submit([{'type':'text','text':'one'}]);r2=self.j.submit([{'type':'text','text':'two'},{'type':'image','source':{'type':'base64','media_type':'image/png','data':'AAAA'}}])
   r3=self.j.submit([{'type':'text','text':'/compact'}]);r4=self.j.submit([{'type':'text','text':'three'}])
   self.assertEqual([r['state'] for r in (r1,r2,r3,r4)],['queued']*4)
  def second(proc):
   yield replay([]);yield assistant('b');yield result()
   self.assertTrue(wait_for(lambda:len(proc.stdin.messages)==2))
   yield replay([]);yield assistant('c');yield result()
   self.assertTrue(wait_for(lambda:len(proc.stdin.messages)==3))
   yield replay([]);yield assistant('d');yield result()
  procs,calls=self.run_procs(first,second)
  self.assertEqual(len(procs),2)
  self.assertIn('--resume',calls[1]);self.assertEqual(calls[1][calls[1].index('--resume')+1],'fixture')
  texts=[[b.get('text') for b in m['message']['content'] if b['type']=='text'] for m in procs[1].stdin.messages]
  self.assertEqual(texts[0][0],'one');self.assertEqual(texts[0][-1],'two')
  self.assertTrue(any(b['type']=='image' for b in procs[1].stdin.messages[0]['message']['content']))
  self.assertEqual(texts[1],['/compact']);self.assertEqual(texts[2],['three'])
  self.assertTrue(self.j.done);self.assertEqual(sum(e['type']=='done' for e in self.j.events),1)
  self.assertFalse(any(e['type']=='queue_cancelled' for e in self.j.events))
  self.assertEqual(self.out.list(),[])
 def test_refused_only_after_job_end(self):
  def script(proc):
   yield replay([]);yield assistant('a');yield result()
  self.run_procs(script)
  self.assertIsNone(self.j.submit([{'type':'text','text':'late'}]))
 def test_replayed_image_not_rendered_twice(self):
  img={'type':'image','source':{'type':'base64','media_type':'image/png','data':'AAAA'}}
  def script(proc):
   yield replay([{'type':'text','text':'regarde'},img]);yield assistant('a');yield result()
  self.run_procs(script)
  echoes=[e for e in self.j.events if e['type']=='message' and e.get('replay')]
  self.assertEqual(len(echoes),1)
  self.assertFalse(any(b['type']=='image' for b in echoes[0]['blocks']))
  self.assertEqual(echoes[0]['blocks'][0]['text'],'regarde')
if __name__=='__main__':unittest.main()
