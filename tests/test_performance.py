import json,sys,tempfile,unittest,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
import relay,studio

class IndexTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.projects=self.root/'projects';self.projects.mkdir();self.folder=self.projects/'project';self.folder.mkdir();self.log=self.folder/'s.jsonl';self.index=self.root/'index.json';self.cwd=self.root/'old';self.cwd.mkdir();self.new=self.root/'new';self.new.mkdir()
  p=patch.object(relay,'ROOT',self.projects);p.start();self.addCleanup(p.stop)
  self.write({'type':'user','sessionId':'s','cwd':str(self.cwd),'message':{'content':'Test'}})
 def write(self,*rows):
  with self.log.open('a',encoding='utf-8') as f:
   for row in rows:f.write(json.dumps(row)+'\n')
 def test_restart_reuses_metadata(self):
  first=relay.scan_sessions(self.index);relay._META_CACHE_ROOT=None
  with patch.object(relay,'get_meta',side_effect=AssertionError('unexpected parse')):self.assertEqual(relay.scan_sessions(self.index),first)
 def test_changed_log_and_deleted_log(self):
  self.assertEqual(relay.scan_sessions(self.index)[0]['cwd'],str(self.cwd));self.write({'type':'assistant','sessionId':'s','cwd':str(self.new),'message':{'content':'done'}});self.assertEqual(relay.scan_sessions(self.index)[0]['cwd'],str(self.new));self.log.unlink();self.assertEqual(relay.scan_sessions(self.index),[])
 def test_large_last_record_does_not_hide_latest_cwd(self):
  self.write({'type':'assistant','sessionId':'s','cwd':str(self.new),'message':{'content':'x'*350000}},['invalid row'])
  self.assertEqual(relay.get_meta(self.log)['cwd'],str(self.new))
 def test_corrupt_index_rebuilt(self):
  self.index.write_text('{');relay._META_CACHE_ROOT=None;self.assertEqual(len(relay.scan_sessions(self.index)),1);self.assertEqual(json.loads(self.index.read_text())['version'],relay._INDEX_VERSION)

class CreditTests(unittest.TestCase):
 def test_provider_credit_error_not_rate_limit(self):
  self.assertTrue(studio.credit_failure('Your credit balance is too low to access the Anthropic API.'));self.assertFalse(studio.credit_failure('rate limit exceeded'));self.assertTrue(studio.early_auth_failure('Insufficient credits'))
 def test_result_blocked(self):
  self.assertEqual(studio.result_event({'is_error':True,'result':'Insufficient credits'})['blocked'],'credits');self.assertIsNone(studio.result_event({'is_error':False,'result':'Insufficient credits'})['blocked'])
 def test_all_keys_cooling_down(self):
  rows=[{'key':'fixture','workspace':'','label':'Test'}];ident=studio.auth_id('fixture','')
  with patch.object(studio,'auth_candidates',return_value=rows),patch.object(studio,'AUTH_COOLDOWN',{ident:time.time()+30}),patch.object(studio,'AUTH_CREDIT_COOLDOWN',{ident:time.time()+30}):
   with self.assertRaisesRegex(ValueError,'Insufficient credits'):studio.choose_auth({})
 def test_only_completed_observed_event_payloads_trimmed(self):
  j=studio.Job({'budget':5});j.done=True;j.events_read_at=1;j.events=[{'type':'message','blocks':[{'data':'large'}]},{'type':'result','blocked':'credits','error':True},{'type':'done'}];k=studio.Job({'budget':5});k.done=True;k.events=list(j.events)
  with patch.object(studio,'JOBS',{j.id:j,k.id:k}):studio.trim_completed_events(301)
  self.assertEqual([x['type'] for x in j.events],['result','done']);self.assertEqual(len(k.events),3);self.assertEqual(studio.job_snapshot(j)['blocked'],'credits')

class InterfaceLanguageTests(unittest.TestCase):
 def test_home_and_effort_labels(self):
  from relay_i18n import translate
  labels=['Reprendre le dernier travail','Demande une modification, une analyse ou une nouvelle tâche…','Configurer l’API','Effort : moyen','Bloqué : crédits insuffisants','Rechercher un modèle…']
  expected=['Resume last task','Request a change, analysis, or new task…','Configure API','Effort: medium','Blocked: insufficient credits','Search for a model…']
  for label,value in zip(labels,expected):self.assertEqual(translate(label),value)

class ResourceTests(unittest.TestCase):
 def test_caps_with_explicit_lower_limit(self):
  from relay_resources import parallel_limit
  self.assertEqual(parallel_limit({}),8);self.assertEqual(parallel_limit({'resourceMode':'eco','maxParallel':8}),8);self.assertEqual(parallel_limit({'resourceMode':'performance','maxParallel':8}),8);self.assertEqual(parallel_limit({'resourceMode':'balanced','maxParallel':1}),1)
 def test_mode_preference_is_validated(self):
  self.assertEqual(studio.clean_preferences({'resourceMode':'eco'}),{'resourceMode':'eco'});self.assertNotIn('resourceMode',studio.clean_preferences({'resourceMode':'invalid'}))
 def test_snapshots_incremental_and_preserve_billing(self):
  j=studio.Job({'budget':5});j.add({'type':'delta','text':'fixture'});j.add({'type':'result','cost':.2,'blocked':'credits','error':True});result=studio.job_snapshot(j);self.assertEqual(result['results'][0]['cost'],.2);self.assertEqual(result['blocked'],'credits');self.assertTrue(result['failed']);self.assertEqual(result['events'],2)
 def test_discovery_omits_known_jobs_and_old_finished_turns(self):
  a=studio.Job({'sid':'a','budget':5,'delegated':True});a.done=True;b=studio.Job({'sid':'a','budget':5,'delegated':True});c=studio.Job({'sid':'c','budget':5});c.add({'type':'result','blocked':'credits','error':True});c.done=True
  with patch.object(studio,'JOBS',{j.id:j for j in [a,b,c]}):
   self.assertEqual({j['id'] for j in studio.discover_jobs()}, {b.id,c.id});self.assertEqual([j['id'] for j in studio.discover_jobs([b.id])],[c.id])
 def test_cache_stats_calls_cached_until_file_changes(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'s.jsonl';p.write_text('{}');studio.cached_calls.cache_clear()
   with patch.object(studio,'read_calls',return_value=[]) as read:
    studio.local_calls(p);studio.local_calls(p);self.assertEqual(read.call_count,1);p.write_text('{}\n');studio.local_calls(p);self.assertEqual(read.call_count,2)
  studio.cached_calls.cache_clear()

if __name__=='__main__':unittest.main()
