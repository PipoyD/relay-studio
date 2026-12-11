import os,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import test_outbox as T
from test_outbox import FakeProcess,assistant,result
import studio

SID='0b7c2a52-1111-4222-8333-444455556666'

class ResumeCheckTests(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.base=Path(tmp.name)
  self.root=self.base/'projects';self.root.mkdir()
  self.cwd=self.base/'work dir';self.cwd.mkdir()
  for p in (patch.object(studio.core,'ROOT',self.root),patch.object(studio,'CREATED_SIDS',set()),patch.object(studio,'lookup',return_value=None)):
   p.start();self.addCleanup(p.stop)
 def transcript(self,cwd,text='{"type":"user"}\n'):
  d=self.root/studio.project_dir_name(cwd);d.mkdir(parents=True,exist_ok=True);(d/(SID+'.jsonl')).write_text(text,encoding='utf-8')
 def test_dir_name_matches_claude_code_rule(self):
  # Claude Code 2.1.319: cwd.replace(/[^a-zA-Z0-9]/g,"-")
  self.assertEqual(studio.project_dir_name(r'C:\Users\example\s&box projects\sample_project'),'C--Users-example-s-box-projects-sample-project')
 def test_existing_transcript_passes(self):
  self.transcript(self.cwd);self.assertIsNone(studio.resume_missing(SID,str(self.cwd)))
 def test_missing_transcript_gives_clear_error(self):
  msg=studio.resume_missing(SID,str(self.cwd))
  self.assertIn('Session introuvable dans ce dossier',msg);self.assertIn(str(self.cwd),msg)
 def test_empty_transcript_counts_as_missing(self):
  # Claude Code only accepts a transcript whose size is above 0.
  self.transcript(self.cwd,'');self.assertIsNotNone(studio.resume_missing(SID,str(self.cwd)))
 def test_session_created_by_relay_is_never_blocked(self):
  studio.CREATED_SIDS.add(SID);self.assertIsNone(studio.resume_missing(SID,str(self.cwd)))
 def test_other_folder_named_in_error(self):
  with patch.object(studio,'lookup',return_value={'id':SID,'cwd':r'D:\autre'}),patch.object(studio,'in_git_repo',return_value=False):
   msg=studio.resume_missing(SID,str(self.cwd))
  self.assertIn(r'D:\autre',msg)
 def test_git_worktree_left_to_claude(self):
  with patch.object(studio,'lookup',return_value={'id':SID,'cwd':r'D:\autre'}),patch.object(studio,'in_git_repo',return_value=True):
   self.assertIsNone(studio.resume_missing(SID,str(self.cwd)))
 def test_long_path_uses_hashed_prefix(self):
  name=studio.project_dir_name(self.cwd)+'-'+'x'*220;d=self.root/(name[:200]+'-abc123');d.mkdir()
  (d/(SID+'.jsonl')).write_text('{}\n',encoding='utf-8')
  with patch.object(studio,'project_dir_name',return_value=name):self.assertIsNone(studio.resume_missing(SID,str(self.cwd)))

class ResumeJobTests(unittest.TestCase):
 setUp=T.WorkerTests.setUp
 def test_missing_session_stops_before_claude(self):
  self.stack.enter_context(patch.object(studio,'resume_missing',return_value='Session introuvable dans ce dossier (x).'))
  with patch.object(studio.subprocess,'Popen') as popen:self.j.run()
  popen.assert_not_called()
  done=[e for e in self.j.events if e['type']=='done'][-1]
  self.assertIn('Session introuvable dans ce dossier',done['error'])
 def test_spawned_session_uses_session_id_and_is_not_checked(self):
  self.stack.enter_context(patch.object(studio,'CREATED_SIDS',set()))
  j=studio.Job({'cwd':str(self.path),'mode':'bypassPermissions','budget':5,'model':'claude-opus-5-5','effort':'medium','content':[{'type':'text','text':'spawn'}]})
  studio.JOBS[j.id]=j;seen={}
  def popen(args,**kw):seen['args']=args;return FakeProcess(lambda p:iter([assistant('a'),result()]))
  with patch.object(studio,'resume_missing',wraps=studio.resume_missing) as check,patch.object(studio.subprocess,'Popen',side_effect=popen):j.run()
  check.assert_not_called()
  self.assertIn('--session-id',seen['args']);self.assertIn(j.sid,studio.CREATED_SIDS)
  self.assertIsNone(studio.resume_missing(j.sid,str(self.path)))

class PrereqTests(unittest.TestCase):
 def test_git_bash_env_path(self):
  with tempfile.TemporaryDirectory() as d:
   bash=Path(d)/'bash.exe';bash.write_bytes(b'')
   with patch.dict(os.environ,{'CLAUDE_CODE_GIT_BASH_PATH':str(bash)}):self.assertEqual(studio.git_bash_path(),str(bash))
 def test_git_bash_from_git_on_path(self):
  with tempfile.TemporaryDirectory() as d:
   (Path(d)/'cmd').mkdir();(Path(d)/'bin').mkdir();(Path(d)/'bin'/'bash.exe').write_bytes(b'')
   env={k:v for k,v in os.environ.items() if k!='CLAUDE_CODE_GIT_BASH_PATH'}
   with patch.dict(os.environ,env,clear=True),patch.object(studio,'Path',side_effect=lambda *a:Path(*a) if not str(a[0]).startswith('C:\\Program Files') else Path(d)/'none'),patch.object(studio.shutil,'which',return_value=str(Path(d)/'cmd'/'git.exe')):
    self.assertEqual(studio.git_bash_path(),str(Path(d)/'bin'/'bash.exe'))
 def test_missing_python_and_git_reported_with_links(self):
  with patch.object(studio,'PREREQS',None),patch.object(studio,'python_works',return_value=False),patch.object(studio,'git_bash_path',return_value=None):
   s=studio.prereq_status()
  self.assertFalse(s['ok']);self.assertFalse(s['python']['ok']);self.assertFalse(s['git']['ok'])
  self.assertTrue(s['python']['url'].startswith('https://www.python.org/'));self.assertTrue(s['git']['url'].startswith('https://git-scm.com/'))
  self.assertIn('Python 3',s['python']['message']);self.assertIn('Git',s['git']['message'])
 def test_store_alias_or_missing_python_fails(self):
  self.assertFalse(studio.python_works(str(Path(tempfile.gettempdir())/'no-such-python.exe')))
 def test_current_python_works(self):
  self.assertTrue(studio.python_works(sys.executable))

if __name__=='__main__':unittest.main()
