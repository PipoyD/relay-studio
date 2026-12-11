import sys,time,tempfile,unittest,threading,os
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
import studio
from relay_resources import descendants,agent_resources

class ScaleTests(unittest.TestCase):
 def test_descendants_excludes_unrelated_processes(self):
  self.assertEqual(descendants({2:1,3:2,4:2,5:4,6:99,7:6},{2,3}),{2,3,4,5})
 def test_twenty_parallel_reservations_atomic(self):
  jobs={};errors=[]
  with patch.object(studio,'PREFS',{'limitUsd':100,'reserveUsd':5,'maxParallel':20,'resourceMode':'eco'}),patch.object(studio,'JOBS',jobs),patch.object(studio,'LEDGER',[]):
   def reserve():
    with studio.LOCK:
     try:
      b=studio.admit_budget(5);j=studio.Job({'budget':b});jobs[j.id]=j
     except ValueError:errors.append(True)
   threads=[threading.Thread(target=reserve) for _ in range(20)]
   for t in threads:t.start()
   for t in threads:t.join()
   self.assertEqual(len(jobs),19);self.assertEqual(sum(j.budget for j in jobs.values()),95)
   self.assertEqual(len(errors),1);self.assertEqual(studio.budget_status()['remaining'],0)
 def test_windows_own_process_measurement(self):
  if os.name!='nt':self.skipTest('Windows process API')
  v=agent_resources([os.getpid()]);self.assertGreaterEqual(v['agent_processes'],1);self.assertGreater(v['agent_ram_mb'],0)
  self.assertEqual(agent_resources([])['agent_ram_mb'],0)
 def test_context_capacity_survives_reload(self):
  rows=[{'sid':'fixture','model':'claude-opus-5-5','context_capacity':1000000}]
  with patch.object(studio,'LEDGER',rows),patch.object(studio,'lookup',return_value=None):
   self.assertEqual(studio.cache_stats('fixture')['context_capacity'],1000000)
if __name__=='__main__':unittest.main()
