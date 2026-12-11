import sys,unittest,tempfile,json
from datetime import datetime,date,timedelta,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
from relay_usage import day_summary,local_day

class DailyUsageTests(unittest.TestCase):
 def row(self,when,cost=1):return {'time':when.timestamp(),'cost':cost,'cost_max':cost+.2,'cost_status':'estimated','usage':{'input_tokens':100,'output_tokens':20,'cache_read_input_tokens':80},'calls':2,'model':'claude-opus-5-5','sid':'fixture'}
 def test_day_local_midnight(self):
  midnight=datetime(2026,12,11);rows=[self.row(midnight-timedelta(seconds=1),3),self.row(midnight,2)]
  v=day_summary(rows,now=(midnight+timedelta(hours=1)).timestamp());self.assertEqual(v['today'],'2026-12-11');self.assertEqual(v['cost'],2);self.assertEqual(v['calls'],2);self.assertEqual(v['tokens']['input_tokens'],100);self.assertEqual(v['by_session']['fixture'],2)
  old=day_summary(rows,'2026-12-10',now=midnight.timestamp());self.assertEqual(old['cost'],3)
 def test_different_timezone(self):
  tz=timezone(timedelta(hours=9));when=datetime(2026,12,10,16,tzinfo=timezone.utc);rows=[self.row(when)]
  v=day_summary(rows,now=when.timestamp(),day_of=lambda t:datetime.fromtimestamp(t,tz).date());self.assertEqual(v['date'],'2026-12-11');self.assertEqual(v['cost'],1)
 def test_empty_day_and_future(self):
  now=datetime(2026,12,11).timestamp();self.assertEqual(day_summary([], '2030-01-01', now)['date'],'2026-12-11');self.assertEqual(day_summary([], '2026-10-10', now)['cost'],0)
 def test_since_and_nodata(self):
  now=datetime(2026,12,11,12);rows=[self.row(now-timedelta(days=2)),self.row(now)]
  v=day_summary(rows,now=now.timestamp());self.assertEqual(v['since'],'2026-12-09');self.assertFalse(v['nodata'])
  self.assertEqual([d['date'] for d in v['recent'] if d.get('nodata')],['2026-12-05','2026-12-06','2026-12-07','2026-12-08'])
  self.assertFalse(any(d.get('nodata') for d in v['recent'] if d['date']>='2026-12-09'))
  old=day_summary(rows,'2026-12-01',now.timestamp());self.assertTrue(old['nodata']);self.assertEqual(old['cost'],0)
  tracked=day_summary(rows,'2026-12-10',now.timestamp());self.assertFalse(tracked['nodata']);self.assertEqual(tracked['cost'],0)
  empty=day_summary([],now=now.timestamp());self.assertIsNone(empty['since']);self.assertFalse(empty['nodata']);self.assertEqual(sum(bool(d.get('nodata')) for d in empty['recent']),6)
 def test_ledger_reload(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'usage.jsonl';w=datetime(2026,12,11,12);p.write_text(json.dumps(self.row(w))+'\n');reloaded=[json.loads(line) for line in p.read_text().splitlines()];self.assertEqual(day_summary(reloaded,now=w.timestamp())['cost'],1)
class IntegrationTests(unittest.TestCase):
 def test_backend_persistence_and_daily(self):
  import studio
  from unittest.mock import patch
  from types import SimpleNamespace
  j=SimpleNamespace(sid='fixture',model='claude-opus-5-5',spent_upper=0.)
  with tempfile.TemporaryDirectory() as d,patch.object(studio,'LEDGER_PATH',Path(d)/'usage.jsonl'),patch.object(studio,'LEDGER',[]),patch.object(studio,'JOBS',{}),patch.object(studio,'PREFS',{}):
   studio.record_cost(j,{'cost':1.2,'cost_max':1.5,'cost_status':'estimated','usage':{'input_tokens':100},'calls':1})
   studio.LEDGER=[];studio.load_ledger();stats=studio.spend_status();self.assertEqual(stats['daily']['cost'],1.2);self.assertEqual(stats['daily_today']['cost'],1.2);self.assertEqual(stats['total'],1.2)
 def test_compaction_boundary_history(self):
  import studio
  from unittest.mock import patch
  rows=[{'type':'system','subtype':'compact_boundary','compactMetadata':{'preTokens':120000,'trigger':'manual'},'timestamp':'2026-12-11T12:00:00Z'},{'type':'user','message':{'content':'Old context'}}]
  with patch.object(studio,'lookup',return_value={'file':'fixture'}),patch.object(studio.core,'reverse_records',return_value=iter(rows)):
   h=studio.history('fixture');self.assertEqual(h[-1]['blocks'][0]['type'],'compact');self.assertEqual(h[-1]['blocks'][0]['pre_tokens'],120000);self.assertEqual(h[0]['blocks'][0]['text'],'Old context')
if __name__=='__main__':unittest.main()
