import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import test_outbox as T
from test_outbox import FakeProcess,line,assistant,result
import studio

# Echo shape of `claude -p --input-format stream-json --replay-user-messages` (2.1.319): a user event with isReplay.
def replay(text):return line({'type':'user','isReplay':True,'message':{'role':'user','content':[{'type':'text','text':text}]}})

class CrashProcess(FakeProcess):
 def wait(self,timeout=None):self.exited=True;return 1

class OutboxReplayTests(unittest.TestCase):
 setUp=T.WorkerTests.setUp;execute=T.WorkerTests.execute
 def test_three_messages_in_one_turn_leave_no_draft(self):
  # Messages sent with "send now" during a turn: claude echoes each one but emits a single result.
  def script(proc):
   yield replay('initial')
   for k in range(3):self.assertEqual(self.j.submit([{'type':'text','text':'pendant tour %d'%k}],force=True)['state'],'sent')
   self.assertEqual([r['state'] for r in self.out.list()],['possibly_sent']*3)
   for k in range(3):yield replay('pendant tour %d'%k)
   yield assistant('a')
   self.assertEqual(self.out.list(),[],'echoed messages must leave the outbox before the result')
   yield result()
  self.execute(script)
  self.assertEqual(self.out.list(),[])
 def test_message_never_echoed_is_kept_after_crash(self):
  def script(proc):
   yield replay('initial')
   self.j.submit([{'type':'text','text':'jamais rejoue'}],force=True)
   yield assistant('a')
  proc=CrashProcess(script)
  with patch.object(studio.subprocess,'Popen',return_value=proc):self.j.run()
  rows=self.out.list()
  self.assertEqual(len(rows),1);self.assertEqual(rows[0]['state'],'possibly_sent');self.assertIn('jamais rejoue',rows[0]['preview'])
 def test_only_echoed_message_removed_when_one_is_missing(self):
  def script(proc):
   yield replay('initial')
   self.j.submit([{'type':'text','text':'recu'}],force=True);self.j.submit([{'type':'text','text':'perdu'}],force=True)
   yield replay('recu');yield assistant('a')
  proc=CrashProcess(script)
  with patch.object(studio.subprocess,'Popen',return_value=proc):self.j.run()
  self.assertEqual([r['preview'] for r in self.out.list()],['perdu'])
 def test_key_ignores_whitespace_and_images(self):
  self.assertEqual(studio.replay_key([{'type':'text','text':' a\n b '},{'type':'image','source':{}}]),studio.replay_key('a b'))

if __name__=='__main__':unittest.main()
