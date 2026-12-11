import sys,json,uuid,tempfile,threading,unittest,http.client
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
import studio
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_outbox import FakeProcess,result,assistant

REAL_RUN=studio.Job.run

class Base(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.a=self.root/'a';self.a.mkdir()
  self.stack=ExitStack();self.addCleanup(self.stack.close)
  self.parent=studio.Job({'sid':'parent','cwd':str(self.a),'mode':'bypassPermissions','budget':5,'model':'claude-opus-5-5','effort':'high','cache_policy':'5m'});self.parent.auth_key='fixture';self.parent.auth_workspace='wrkspc_test'
  for name,value in [('JOBS',{self.parent.id:self.parent}),('MAIL',{}),('ROOT_COUNTS',{}),('AUTO_WAIT',{}),('PREFS',{'autoMessages':True}),('LEDGER',[]),('LEDGER_PATH',self.root/'u.jsonl'),('PREFS_PATH',self.root/'preferences.json'),('DELEGATED_BUDGET',0.),('SESSION_SETTINGS_DIRTY',False)]:
   self.stack.enter_context(patch.object(studio,name,value))
  self.stack.enter_context(patch.object(studio,'persist_mail'))
  # Jobs are registered but no claude process is started.
  self.stack.enter_context(patch.object(studio.Job,'run',lambda self:None))
 def spawn(self,text='Audit the shaders',**kw):
  return studio.spawn_session('parent',text,kw.pop('title','Shader audit'),kw.pop('model',None),kw.pop('effort',None),kw.pop('job',self.parent.id))

class SpawnTests(Base):
 def test_creates_new_delegated_session(self):
  r=self.spawn(model='claude-sonnet-5-5',effort='low')
  self.assertEqual((r['state'],r['launched']),('starting',True))
  j=studio.JOBS[r['job_id']];self.assertEqual(j.sid,r['session_id']);uuid.UUID(j.sid);self.assertNotEqual(j.sid,'parent')
  self.assertIsNone(j.body.get('sid'))
  self.assertEqual((j.cwd,j.model,j.effort,j.run_mode,j.cache_policy),(str(self.a),'claude-sonnet-5-5','low','bypassPermissions','5m'))
  self.assertEqual((j.delegated,j.origin,j.root,j.title,j.body['key'],j.body['workspace']),(True,'parent',self.parent.root,'Shader audit','fixture','wrkspc_test'))
  self.assertIn('Audit the shaders',j.body['content'][0]['text'])
  self.assertEqual(studio.ROOT_COUNTS[self.parent.root],1)
  self.assertEqual(studio.PREFS['sessionSettings'][j.sid],{'model':'claude-sonnet-5-5','effort':'low','mode':'bypassPermissions','title':'Shader audit','parent':'parent'})
 def test_invalid_model_and_effort_fall_back_to_parent(self):
  r=self.spawn(model='bad model;rm',effort='turbo');j=studio.JOBS[r['job_id']]
  self.assertEqual((j.model,j.effort),('claude-opus-5-5','high'));self.assertEqual(len(r['warnings']),2)
 def test_default_title_is_prompt_start(self):
  r=self.spawn(text='  Check\nthe   river shader  ',title='');self.assertEqual(studio.JOBS[r['job_id']].title,'Check the river shader')
 def test_requires_full_access(self):
  self.parent.run_mode='manual';r=self.spawn()
  self.assertEqual((r['state'],r['launched'],r['job_id']),('launch_requested',False,None));self.assertEqual(len(studio.JOBS),1)
 def test_inactive_or_foreign_parent_blocked(self):
  self.assertEqual(self.spawn(job='unknown')['state'],'blocked')
  self.parent.done=True;self.assertEqual(self.spawn()['state'],'blocked');self.assertEqual(len(studio.JOBS),1)
 def test_duplicate_call_does_not_launch_twice(self):
  first=self.spawn();second=self.spawn()
  self.assertTrue(second['duplicate']);self.assertFalse(second['launched']);self.assertEqual(second['session_id'],first['session_id']);self.assertEqual(len(studio.JOBS),2)
 def test_limits(self):
  studio.PREFS['maxDelegated']=1;self.assertTrue(self.spawn('one')['launched'])
  r=self.spawn('two');self.assertEqual(r['state'],'blocked');self.assertIn('simultanées',r['message'])
  studio.PREFS['maxDelegated']=5;studio.ROOT_COUNTS[self.parent.root]=10
  self.assertEqual(self.spawn('three')['state'],'blocked');self.assertEqual(len(studio.JOBS),2)
 def test_delegated_budget_limit(self):
  studio.PREFS['delegatedBudget']=1;r=self.spawn();self.assertEqual(r['state'],'blocked');self.assertIn('Budget',r['message'])
 def test_status_visible_for_new_session(self):
  r=self.spawn();rows=[x for x in studio.discover_jobs(['']) if x['sid']==r['session_id']]
  self.assertEqual(len(rows),1);self.assertFalse(rows[0]['done']);self.assertTrue(rows[0]['delegated']);self.assertEqual((rows[0]['origin'],rows[0]['title']),('parent','Shader audit'))
 def test_new_session_starts_with_session_id_not_resume(self):
  j=studio.JOBS[self.spawn()['job_id']];seen={}
  def popen(args,**kw):
   seen['args']=args;seen['cwd']=kw['cwd'];return FakeProcess(lambda p:iter([assistant('a'),result()]))
  with ExitStack() as st:
   st.enter_context(patch.object(studio,'choose_auth',return_value=({'key':'fixture','workspace':'','label':'T'},None)))
   st.enter_context(patch.object(studio.core,'exe_path',return_value='mock-claude.exe'));st.enter_context(patch.object(studio,'cache_stats',return_value={}))
   st.enter_context(patch.object(studio.subprocess,'Popen',side_effect=popen))
   REAL_RUN(j)
  a=seen['args'];self.assertNotIn('--resume',a);self.assertEqual(a[a.index('--session-id')+1],j.sid);self.assertEqual(seen['cwd'],str(self.a))
  self.assertEqual(a[a.index('--model')+1],'claude-opus-5-5');self.assertTrue(j.done)

class SettingsTests(Base):
 def test_remember_caps_and_orders(self):
  for i in range(studio.SESSION_SETTINGS_MAX+20):studio.remember_session_settings('s%d'%i,'claude-opus-5-5','high','manual')
  studio.remember_session_settings('s30','claude-fable-5-2',None,'plan')
  m=studio.PREFS['sessionSettings'];self.assertEqual(len(m),studio.SESSION_SETTINGS_MAX);self.assertNotIn('s0',m)
  self.assertEqual(list(m)[-1],'s30');self.assertEqual(m['s30'],{'model':'claude-fable-5-2','mode':'plan'})
 def test_title_kept_on_later_start(self):
  studio.remember_session_settings('x','m1','low','manual','Title');studio.remember_session_settings('x','m2','high','manual')
  self.assertEqual(studio.PREFS['sessionSettings']['x'],{'model':'m2','effort':'high','mode':'manual','title':'Title'})
 def test_clean_preferences_filters_rows(self):
  out=studio.clean_preferences({'sessionSettings':{'ok':{'model':'claude-opus-5-5','effort':'max','mode':'auto'},'bad':{'model':'a b','effort':'x','mode':'root'},'':{'model':'m'},'n':'str'}})
  self.assertEqual(out['sessionSettings'],{'ok':{'model':'claude-opus-5-5','effort':'max','mode':'auto'}})
 def test_flush_writes_once(self):
  studio.remember_session_settings('x','m1','low','manual');self.assertFalse(studio.PREFS_PATH.exists())
  studio.flush_session_settings();data=json.loads(studio.PREFS_PATH.read_text(encoding='utf-8'))
  self.assertEqual(data['sessionSettings']['x']['model'],'m1');self.assertFalse(studio.SESSION_SETTINGS_DIRTY)
  studio.PREFS_PATH.unlink();studio.flush_session_settings();self.assertFalse(studio.PREFS_PATH.exists())
 def test_preferences_post_keeps_map(self):
  studio.remember_session_settings('x','m1','low','manual')
  with patch.object(studio,'atomic_write'),patch.object(studio,'apply_backend_priority'):studio.save_preferences({'model':'claude-opus-5-5'})
  self.assertIn('x',studio.PREFS['sessionSettings'])
 def test_delegated_settings(self):
  self.assertEqual(studio.delegated_settings(self.parent,'t'),('claude-opus-5-5','high','bypassPermissions'))
  studio.remember_session_settings('t','claude-fable-5-2',None,'manual')
  self.assertEqual(studio.delegated_settings(self.parent,'t'),('claude-fable-5-2',None,'manual'))
  self.parent.run_mode='plan';self.assertEqual(studio.delegated_settings(self.parent,'t')[2],'plan')
  self.parent.run_mode='acceptEdits';studio.remember_session_settings('t','claude-fable-5-2','low','bypassPermissions')
  self.assertEqual(studio.delegated_settings(self.parent,'t'),('claude-fable-5-2','low','acceptEdits'))
 def test_route_message_uses_target_settings(self):
  b=self.root/'b';b.mkdir();studio.PREFS['crossProjectMessages']=True
  studio.remember_session_settings('child','claude-sonnet-5-5','medium','bypassPermissions')
  with patch.object(studio,'lookup',return_value={'id':'child','cwd':str(b)}),patch.object(studio,'resolved_directory',return_value=str(b)):
   r=studio.route_message('parent','child','Do it','launch',self.parent.id)
  j=studio.JOBS[r['job_id']];self.assertEqual((j.model,j.effort,j.run_mode),('claude-sonnet-5-5','medium','bypassPermissions'))
 def test_session_title_overlay(self):
  studio.remember_session_settings('s1','m','low','manual','Shader audit')
  rows=[{'id':'s1','file':'f','cwd':str(self.a),'title':'Session Relay créée par…','mtime':1}]
  with patch.object(studio.core,'scan_sessions',return_value=rows),patch.object(studio,'META_AT',0),patch.object(studio,'META',[]),patch.object(studio,'META_BY_ID',{}),patch.object(studio,'META_PUBLIC',[]):
   self.assertEqual(studio.sessions(True)[0]['title'],'Shader audit')
 def test_spawn_persists_parent_link(self):
  r=self.spawn();sid=r['session_id']
  self.assertEqual(studio.PREFS['sessionSettings'][sid]['parent'],'parent')
  studio.flush_session_settings();data=json.loads(studio.PREFS_PATH.read_text(encoding='utf-8'))
  self.assertEqual(data['sessionSettings'][sid]['parent'],'parent')
  # A later start of the child (user message, delegated resume) keeps the link and the title.
  studio.remember_session_settings(sid,'claude-sonnet-5-5','low','manual')
  self.assertEqual(studio.PREFS['sessionSettings'][sid],{'model':'claude-sonnet-5-5','effort':'low','mode':'manual','title':'Shader audit','parent':'parent'})
 def test_parent_exposed_in_session_list(self):
  studio.remember_session_settings('kid','m','low','manual','Child',parent='par')
  rows=[{'id':'par','file':'f1','cwd':str(self.a),'title':'Parent','mtime':1},{'id':'kid','file':'f2','cwd':str(self.a),'title':'Session Relay créée par…','mtime':2},{'id':'plain','file':'f3','cwd':str(self.a),'title':'Plain','mtime':3}]
  with patch.object(studio.core,'scan_sessions',return_value=rows),patch.object(studio,'META_AT',0),patch.object(studio,'META',[]),patch.object(studio,'META_BY_ID',{}),patch.object(studio,'META_PUBLIC',[]):
   out={x['id']:x for x in studio.sessions(True)}
  self.assertEqual((out['kid']['parent'],out['kid']['title']),('par','Child'));self.assertNotIn('parent',out['par']);self.assertNotIn('parent',out['plain'])
 def test_parent_link_survives_cap(self):
  studio.remember_session_settings('kid','m','low','manual','Child',parent='par')
  for i in range(studio.SESSION_SETTINGS_MAX+20):studio.remember_session_settings('s%d'%i,'claude-opus-5-5','high','manual')
  m=studio.PREFS['sessionSettings'];self.assertEqual(len(m),studio.SESSION_SETTINGS_MAX);self.assertEqual(m['kid']['parent'],'par')
  self.assertNotIn('s0',m);self.assertEqual(list(m)[-1],'s%d'%(studio.SESSION_SETTINGS_MAX+19))
 def test_parent_validation(self):
  out=studio.clean_session_settings({'a':{'parent':'a','mode':'manual'},'b':{'parent':5,'mode':'manual'},'c':{'parent':'x'*101,'mode':'manual'},'d':{'parent':'p'}})
  self.assertEqual(out,{'a':{'mode':'manual'},'b':{'mode':'manual'},'c':{'mode':'manual'},'d':{'parent':'p'}})

class SpawnEndpointTests(unittest.TestCase):
 def setUp(self):
  self.server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler);self.port=self.server.server_address[1]
  for p in (patch.object(studio,'PORT',self.port),patch.object(studio,'JOBS',{}),patch.object(studio,'AUTO_WAIT',{}),patch.object(studio,'UPDATING',False)):p.start();self.addCleanup(p.stop)
  threading.Thread(target=self.server.serve_forever,daemon=True).start();self.addCleanup(self.server.server_close);self.addCleanup(self.server.shutdown)
 def call(self,headers,body):
  c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3);h={'Host':'127.0.0.1:%d'%self.port};h.update(headers)
  c.putrequest('POST','/api/spawn-session',skip_host=True)
  for k,v in h.items():c.putheader(k,v)
  data=json.dumps(body).encode();c.putheader('Content-Length',str(len(data)));c.endheaders(data);r=c.getresponse();out=(r.status,json.loads(r.read()));c.close();return out
 def test_guards_and_validation(self):
  tok={'X-Relay-Token':studio.TOKEN};ok={'from':'parent','job':'none','text':'hello'}
  self.assertEqual(self.call({},ok)[0],403)
  self.assertEqual(self.call(dict(tok,Host='evil.com'),ok)[0],403)
  self.assertEqual(self.call(dict(tok,Origin='http://evil.com'),ok)[0],403)
  self.assertEqual(self.call(tok,dict(ok,text='x'*20001))[0],400)
  self.assertEqual(self.call(tok,dict(ok,text='  '))[0],400)
  self.assertEqual(self.call(tok,dict(ok,title=5))[0],400)
  status,body=self.call(tok,ok);self.assertEqual(status,200);self.assertEqual((body['state'],body['launched']),('blocked',False))

if __name__=='__main__':unittest.main()
