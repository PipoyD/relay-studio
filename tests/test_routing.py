import sys,unittest,tempfile
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
import studio

class RoutingTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.a=self.root/'a';self.b=self.root/'b';self.a.mkdir();self.b.mkdir()
  self.parent=studio.Job({'sid':'parent','cwd':str(self.a),'mode':'bypassPermissions','budget':5,'model':'test','effort':'high'});self.parent.auth_key='fixture';self.parent.auth_workspace='wrkspc_test'
  for p in (patch.object(studio,'JOBS',{self.parent.id:self.parent}),patch.object(studio,'MAIL',{}),patch.object(studio,'ROOT_COUNTS',{}),patch.object(studio,'AUTO_WAIT',{}),patch.object(studio,'PREFS',{'autoMessages':True}),patch.object(studio,'LEDGER',[]),patch.object(studio,'lookup',return_value={'id':'child','cwd':str(self.a)}),patch.object(studio,'resolved_directory',return_value=str(self.b)),patch.object(studio,'persist_mail'),patch.object(studio.threading.Thread,'start')):
   p.start();self.addCleanup(p.stop)
 def send(self,text='Report',kind='note'):return studio.route_message('parent','child',text,kind,self.parent.id)
 def test_return_report_different_project(self):
  studio.MAIL['parent']=[{'from':'child','kind':'launch','processed':True}]
  self.assertTrue(self.send()['launched']);self.assertEqual(len(studio.JOBS),2);self.assertTrue(self.send()['duplicate'])
 def test_unrelated_project_protected(self):self.assertEqual(self.send()['state'],'launch_requested')
 def test_opt_in_cross_project(self):
  self.assertEqual(self.send()['state'],'launch_requested');studio.PREFS['crossProjectMessages']=True
  self.assertTrue(self.send()['launched']);self.assertEqual(len(studio.MAIL['child']),1)
 def test_recover_active_old_report(self):
  studio.MAIL['parent']=[{'from':'child','kind':'launch','processed':True}]
  j=studio.Job({'sid':'child','cwd':str(self.b),'mode':'bypassPermissions','budget':5,'model':'test'});j.proc=Mock();studio.JOBS[j.id]=j
  studio.MAIL['child']=[{'id':'old','from':'parent','kind':'note','state':'launch_requested','processed':False,'text':'Report'}]
  studio.recover_active_reports();studio.recover_active_reports();self.assertEqual(len(j.queue),1);self.assertEqual(studio.MAIL['child'][0]['state'],'queued_to_running')
 def test_root_budget_not_global(self):
  studio.PREFS.update(crossProjectMessages=True,delegatedBudget=5)
  old=studio.Job({'sid':'old','cwd':str(self.b),'mode':'bypassPermissions','budget':5,'model':'test','delegated':True,'root':'different-root'});old.done=True;old.spent_upper=5;studio.JOBS[old.id]=old
  self.assertTrue(self.send()['launched'])
 def test_git_nested_and_linked_worktree(self):
  git=self.a/'.git';git.mkdir();(git/'worktrees').mkdir();linked=git/'worktrees'/'b';linked.mkdir();(linked/'commondir').write_text('../..');(self.b/'.git').write_text('gitdir: '+str(linked));nested=self.b/'assets';nested.mkdir();studio.core.project_key.cache_clear()
  self.assertTrue(studio.same_project(str(self.a),str(nested)))
if __name__=='__main__':unittest.main()
