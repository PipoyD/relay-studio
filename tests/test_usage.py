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
 def test_ledger_reload(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'usage.jsonl';w=datetime(2026,12,11,12);p.write_text(json.dumps(self.row(w))+'\n');reloaded=[json.loads(line) for line in p.read_text().splitlines()];self.assertEqual(day_summary(reloaded,now=w.timestamp())['cost'],1)
if __name__=='__main__':unittest.main()
