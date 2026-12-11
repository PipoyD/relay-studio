import sys,os,json,time,tempfile,threading,unittest,subprocess,http.client
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
import studio
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_outbox import FakeProcess,result,assistant

FULL='sk-ant-'+'TEST-ONLY-'+'A'*30+'WXYZ'

class HostOriginTests(unittest.TestCase):
 def test_host_origin_rules(self):
  ok=studio.host_origin_ok
  self.assertTrue(ok('127.0.0.1:5000',None,5000));self.assertTrue(ok('localhost:5000','http://localhost:5000',5000));self.assertTrue(ok('127.0.0.1:5000','http://127.0.0.1:5000',5000))
  for host in (None,'','evil.com','evil.com:5000','127.0.0.1','127.0.0.1:5001','127.0.0.1.evil.com:5000','[::1]:5000'):self.assertFalse(ok(host,None,5000),host)
  for origin in ('null','http://evil.com','https://127.0.0.1:5000','http://127.0.0.1:5001','http://127.0.0.1:5000.evil.com'):self.assertFalse(ok('127.0.0.1:5000',origin,5000),origin)

class OpenPathTests(unittest.TestCase):
 def setUp(self):
  t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.root=Path(t.name).resolve();self.cwd=self.root/'proj';(self.cwd/'docs').mkdir(parents=True)
  (self.cwd/'docs'/'a.md').write_text('x');(self.root/'outside.md').write_text('x')
  for name in ('tool.exe','s.ps1','v.vbs','x.js','p.py','l.lnk','m.msi','r.reg','h.hta','c.cmd'):(self.cwd/name).write_text('x')
 def test_exists_and_line_suffix(self):
  r=studio.resolve_open_path
  self.assertEqual(r('docs/a.md',str(self.cwd)),self.cwd/'docs'/'a.md');self.assertEqual(r('docs\\a.md:12:3',str(self.cwd)),self.cwd/'docs'/'a.md');self.assertEqual(r('docs/a.md#L4',str(self.cwd)),self.cwd/'docs'/'a.md')
  self.assertEqual(r('docs/',str(self.cwd)),self.cwd/'docs');self.assertEqual(r(str(self.cwd/'docs'/'a.md')),self.cwd/'docs'/'a.md');self.assertEqual(r((self.cwd/'docs'/'a.md').as_uri()),self.cwd/'docs'/'a.md')
  for bad in ('docs/none.md','',None,'a\0b','x'*5000):self.assertIsNone(r(bad,str(self.cwd)),bad)
 def test_relative_needs_valid_cwd(self):
  r=studio.resolve_open_path
  for cwd in ('','relative/dir',str(self.cwd/'docs'/'a.md'),str(self.root/'nope')):self.assertIsNone(r('docs/a.md',cwd),cwd)
 def test_traversal_stays_in_cwd(self):
  r=studio.resolve_open_path
  self.assertIsNone(r('../outside.md',str(self.cwd)));self.assertIsNone(r('docs/../../outside.md',str(self.cwd)))
  self.assertEqual(r('docs/../docs/a.md',str(self.cwd)),self.cwd/'docs'/'a.md')
  self.assertEqual(r(str(self.root/'outside.md'),str(self.cwd)),self.root/'outside.md')
  self.assertIsNone(r('\\\\server\\share\\a.md',str(self.cwd)));self.assertIsNone(r('//server/share/a.md',str(self.cwd)))
 def test_blocked_extensions_reveal(self):
  for name in ('tool.exe','s.ps1','v.vbs','x.js','p.py','l.lnk','m.msi','r.reg','h.hta','c.cmd'):
   self.assertEqual(studio.open_action(studio.resolve_open_path(name,str(self.cwd))),'reveal',name)
  self.assertEqual(studio.open_action(self.cwd/'docs'/'a.md'),'open');self.assertEqual(studio.open_action(self.cwd/'docs'),'open');self.assertEqual(studio.open_action(self.cwd/'docs'/'a.md',True),'reveal')
 def test_open_local_uses_no_shell(self):
  if os.name!='nt':self.skipTest('Windows only')
  with patch.object(studio.subprocess,'Popen') as popen,patch.object(studio.os,'startfile',create=True) as start:
   studio.open_local(self.cwd/'docs'/'a.md','reveal');args=popen.call_args.args[0];self.assertEqual(args,['explorer.exe','/select,',str(self.cwd/'docs'/'a.md')]);self.assertNotIn('shell',popen.call_args.kwargs)
   studio.open_local(self.cwd/'docs'/'a.md','open');start.assert_called_once_with(str(self.cwd/'docs'/'a.md'))

class ServerTests(unittest.TestCase):
 def setUp(self):
  self.server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler);self.port=self.server.server_address[1]
  for p in (patch.object(studio,'PORT',self.port),patch.object(studio,'JOBS',{}),patch.object(studio,'AUTO_WAIT',{}),patch.object(studio,'UPDATING',False),patch.object(studio,'KEY_TOKENS',{})):p.start();self.addCleanup(p.stop)
  threading.Thread(target=self.server.serve_forever,daemon=True).start();self.addCleanup(self.server.server_close);self.addCleanup(self.server.shutdown)
 def call(self,method,path,headers=None,body=None):
  c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=3);h={'Host':'127.0.0.1:%d'%self.port};h.update(headers or {})
  c.putrequest(method,path,skip_host=True)
  for k,v in h.items():c.putheader(k,v)
  data=json.dumps(body).encode() if body is not None else b''
  c.putheader('Content-Length',str(len(data)));c.endheaders(data);r=c.getresponse();out=(r.status,r.read());c.close();return out
 def test_bad_host_and_origin_rejected(self):
  tok={'X-Relay-Token':studio.TOKEN}
  self.assertEqual(self.call('GET','/api/instance',dict(tok,Host='evil.com'))[0],403)
  self.assertEqual(self.call('GET','/',{'Host':'attacker.example:%d'%self.port})[0],403)
  self.assertEqual(self.call('GET','/api/instance',dict(tok,Origin='http://evil.com'))[0],403)
  self.assertEqual(self.call('POST','/api/shutdown',dict(tok,Origin='http://evil.com'),{})[0],403)
  self.assertEqual(self.call('GET','/api/instance',dict(tok,Origin='http://127.0.0.1:%d'%self.port))[0],200)
  self.assertEqual(self.call('GET','/',{'Host':'localhost:%d'%self.port})[0],200)
 def test_every_api_route_requires_token(self):
  for path in ('/api/instance','/api/updates','/api/resources','/api/spending','/api/key-profiles','/api/preferences','/api/credentials','/api/sessions','/api/history','/api/cache-stats','/api/last-cost','/api/config','/api/outbox','/api/outbox-message','/api/mailbox','/api/mail','/api/jobs','/api/events','/api/nonexistent'):
   self.assertEqual(self.call('GET',path)[0],403,path)
   self.assertEqual(self.call('GET',path,{'X-Relay-Token':'wrong'})[0],403,path)
  for path in ('/api/shutdown','/api/start','/api/credentials','/api/open','/api/nonexistent'):self.assertEqual(self.call('POST',path,None,{})[0],403,path)
 def test_open_route_checks(self):
  tok={'X-Relay-Token':studio.TOKEN}
  with tempfile.TemporaryDirectory() as d,patch.object(studio,'open_local') as opener:
   root=Path(d);(root/'doc.md').write_text('x');(root/'run.bat').write_text('x')
   self.assertEqual(self.call('POST','/api/open',{'X-Relay-Token':'wrong'},{'path':'doc.md','cwd':d})[0],403)
   self.assertEqual(self.call('POST','/api/open',dict(tok,Origin='http://evil.com'),{'path':'doc.md','cwd':d})[0],403)
   opener.assert_not_called()
   st,body=self.call('POST','/api/open',tok,{'path':'doc.md:12','cwd':d});self.assertEqual(st,200);self.assertEqual(json.loads(body)['action'],'open')
   st,body=self.call('POST','/api/open',tok,{'path':'run.bat','cwd':d});self.assertEqual(json.loads(body)['action'],'reveal')
   st,body=self.call('POST','/api/open',tok,{'path':'doc.md','cwd':d,'reveal':True});self.assertEqual(json.loads(body)['action'],'reveal')
   self.assertEqual([c.args[1] for c in opener.call_args_list],['open','reveal','reveal'])
   st,body=self.call('POST','/api/open',tok,{'path':'missing.md','cwd':d});self.assertEqual(st,404);self.assertTrue(json.loads(body)['missing'])
   self.assertEqual(opener.call_count,3)

 def test_job_key_endpoint_needs_job_token(self):
  studio.KEY_TOKENS['jobtok']=FULL
  self.assertEqual(self.call('GET','/api/job-key')[0],403)
  self.assertEqual(self.call('GET','/api/job-key',{'X-Relay-Key-Token':'x'})[0],403)
  self.assertEqual(self.call('GET','/api/job-key',{'X-Relay-Key-Token':studio.TOKEN})[0],403)
  self.assertEqual(self.call('GET','/api/job-key',{'X-Relay-Key-Token':'jobtok','Host':'evil.com'})[0],403)
  code,body=self.call('GET','/api/job-key',{'X-Relay-Key-Token':'jobtok'});self.assertEqual(code,200);self.assertEqual(json.loads(body)['key'],FULL)
  studio.KEY_TOKENS.clear();self.assertEqual(self.call('GET','/api/job-key',{'X-Relay-Key-Token':'jobtok'})[0],403)

class ChildEnvTests(unittest.TestCase):
 def test_child_env_has_no_api_key(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);path=Path(tmp.name)
  j=studio.Job({'sid':'fixture','cwd':str(path),'mode':'bypassPermissions','budget':5,'model':'claude-opus-5-5','effort':'medium','content':[{'type':'text','text':'hi'}]})
  seen={}
  def popen(args,**kw):
   seen['args']=args;seen['env']=dict(kw['env']);seen['tokens']=dict(studio.KEY_TOKENS)
   return FakeProcess(lambda p:iter([assistant('a'),result()]))
  from contextlib import ExitStack
  with ExitStack() as st:
   for name,value in [('PREFS',{}),('OUTBOX',studio.Outbox(path/'ob')),('JOBS',{j.id:j}),('MAIL',{}),('AUTO_WAIT',{}),('LEDGER',[]),('LEDGER_PATH',path/'u.jsonl'),('KEY_TOKENS',{}),('KNOWN_KEYS',set())]:st.enter_context(patch.object(studio,name,value))
   st.enter_context(patch.object(studio,'choose_auth',return_value=({'key':FULL,'workspace':'','label':'T'},None)))
   st.enter_context(patch.object(studio.core,'exe_path',return_value='mock-claude.exe'));st.enter_context(patch.object(studio,'persist_mail'));st.enter_context(patch.object(studio,'cache_stats',return_value={}));st.enter_context(patch.object(studio,'resume_missing',return_value=None))
   st.enter_context(patch.dict(os.environ,{'ANTHROPIC_API_KEY':'sk-ant-'+'INHERITED-FROM-USER','ANTHROPIC_AUTH_TOKEN':'tok-inherited'}))
   st.enter_context(patch.object(studio.subprocess,'Popen',side_effect=popen))
   j.run();self.assertEqual(studio.KEY_TOKENS,{})
  env=seen['env'];self.assertNotIn('ANTHROPIC_API_KEY',env);self.assertNotIn('ANTHROPIC_AUTH_TOKEN',env)
  blob=json.dumps(env)+' '.join(seen['args'])
  self.assertNotIn(FULL,blob);self.assertNotIn('INHERITED-FROM-USER',blob)
  self.assertEqual(list(seen['tokens'].values()),[FULL])
  settings=json.loads(seen['args'][seen['args'].index('--settings')+1]);self.assertIn('--key',settings['apiKeyHelper']);self.assertEqual(settings['crossSessionInbound'],'accept')
  self.assertEqual(env['RELAY_KEY_TOKEN'],list(seen['tokens'])[0])
  bridge=json.loads(seen['args'][seen['args'].index('--mcp-config')+1])['mcpServers']['relay_sessions']['env']
  self.assertNotIn('ANTHROPIC_API_KEY',bridge);self.assertNotIn(FULL,json.dumps(bridge))

class MaskingTests(unittest.TestCase):
 def test_mask(self):
  m=studio.mask_secrets('boom '+FULL+' end');self.assertNotIn(FULL,m);self.assertIn('sk-ant-\u2026WXYZ',m)
  with patch.object(studio,'KNOWN_KEYS',{'plainkey-1234567890'}):self.assertEqual(studio.mask_secrets('x plainkey-1234567890 y'),'x sk-ant-\u20267890 y')
 def test_events_and_responses_masked(self):
  j=studio.Job({'budget':1});j.add({'type':'done','code':1,'error':'401 invalid x-api-key '+FULL});j.add({'type':'warning','text':FULL})
  self.assertNotIn(FULL,json.dumps(j.events))
 def test_http_error_masked(self):
  class H(studio.Handler):
   def __init__(self):pass
  h=H();sent=[]
  h.send_response=lambda *a:None;h.send_header=lambda *a:None;h.end_headers=lambda:None
  class W:
   def write(self,d):sent.append(d)
  h.wfile=W();h.response({'error':'fail '+FULL},500);self.assertNotIn(FULL.encode(),sent[0])

class WriterTests(unittest.TestCase):
 def test_big_stdin_does_not_block_stdout(self):
  code="import sys,time\nsys.stdout.write('x'*3000000+'\\n');sys.stdout.flush()\nline=sys.stdin.readline();sys.stdout.write('GOT %d\\n'%len(line));sys.stdout.flush()\n"
  p=subprocess.Popen([sys.executable,'-c',code],stdin=subprocess.PIPE,stdout=subprocess.PIPE,encoding='utf-8',bufsize=1)
  j=studio.Job({'budget':1});j.proc=p;j.start_writer()
  t0=time.time();self.assertTrue(j.send({'type':'user','data':'y'*4_000_000}));self.assertLess(time.time()-t0,2)
  j.close_stdin();out=[]
  t=threading.Thread(target=lambda:out.extend(p.stdout),daemon=True);t.start();t.join(20)
  self.assertFalse(t.is_alive());self.assertTrue(any(l.startswith('GOT ') and int(l.split()[1])>4_000_000 for l in out))
  p.wait(10)
 def test_send_false_when_pipe_dead(self):
  p=subprocess.Popen([sys.executable,'-c','pass'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,encoding='utf-8');p.wait(10)
  j=studio.Job({'budget':1});j.proc=p;j.start_writer();j.send({'a':1});time.sleep(.5)
  self.assertFalse(j.send({'a':2}))
if __name__=='__main__':unittest.main()
