import sys,unittest,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
import studio

class BudgetGuardTests(unittest.TestCase):
 def setUp(self):
  self.j=studio.Job({'budget':5})
 def test_reserve_and_admission(self):
  prefs={'limitUsd':20,'reserveUsd':3,'limitHours':5}
  ledger=[{'time':time.time(),'cost':12,'cost_max':12,'cost_status':'estimated'}]
  with patch.object(studio,'PREFS',prefs),patch.object(studio,'LEDGER',ledger),patch.object(studio,'JOBS',{}):
   self.assertEqual(studio.spend_status()['remaining'],5)
   self.assertEqual(studio.admit_budget(8),5)
   ledger[0]['cost_max']=17
   with self.assertRaises(ValueError):studio.admit_budget(1)
 def test_reserved_parallel_budget(self):
  with patch.object(studio,'PREFS',{'limitUsd':20,'reserveUsd':3}),patch.object(studio,'LEDGER',[]),patch.object(studio,'JOBS',{'a':self.j}):
   self.assertEqual(studio.admit_budget(20),12)
 def test_stop_after_budget(self):
  self.j.spent_upper=5
  with patch.object(studio,'PREFS',{}),patch.object(studio,'LEDGER',[]),patch.object(studio,'JOBS',{}):
   self.assertEqual(studio.stop_reason(self.j,studio.spend_status()),'budget')
   self.assertIsNone(self.j.submit([{'type':'text','text':'fixture'}],True))
 def test_native_limit_classification(self):
  self.assertEqual(studio.result_block({'subtype':'error_max_budget_usd'}),'budget')
  self.assertEqual(studio.result_block({'is_error':True,'result':'Prompt is too long'}),'context')
  self.assertEqual(studio.result_block({'is_error':True,'result':'Credit balance is too low'}),'credits')
  self.assertIsNone(studio.result_block({'is_error':False,'result':'context limit'}))
 def test_context_settings(self):
  prefs={'contextWindows':{'__default__':300000,'existing':500000,'invalid':42}}
  self.assertEqual(studio.clean_preferences(prefs)['contextWindows'],{'__default__':300000,'existing':500000})
  with patch.object(studio,'PREFS',studio.clean_preferences(prefs)):
   self.assertEqual(studio.Job({'sid':'existing','budget':1}).context_window,500000)
   self.assertEqual(studio.Job({'budget':1}).context_window,300000)
 def test_context_snapshot(self):
  self.j.add({'type':'context_usage','tokens':120000})
  self.assertEqual(studio.job_snapshot(self.j)['last_context'],120000)
  self.j.add({'type':'system','subtype':'compact_boundary','compact_metadata':{'postTokens':32000}})
  self.assertEqual(studio.job_snapshot(self.j)['last_context'],32000)
if __name__=='__main__':unittest.main()
