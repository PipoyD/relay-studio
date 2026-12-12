import json,shutil,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import test_security as S
import studio

SID='11111111-2222-4333-8444-555555555555';KID='99999999-2222-4333-8444-555555555555'

class SessionManageTests(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup);self.base=Path(tmp.name)
  self.root=self.base/'projects';self.proj=self.root/'C--work';self.proj.mkdir(parents=True)
  self.file=self.proj/(SID+'.jsonl');self.file.write_text('{"type":"user"}\n',encoding='utf-8')
  (self.proj/SID/'subagents').mkdir(parents=True);(self.proj/SID/'subagents'/'a.jsonl').write_text('{}\n',encoding='utf-8')
  self.meta={SID:{'id':SID,'file':str(self.file),'cwd':'C:\\work','title':'Transcript title'}}
  prefs={'sessionSettings':{SID:{'model':'claude-opus-5-5','title':'Ancien'},KID:{'parent':SID,'title':'Enfant'}},'contextWindows':{SID:400000}}
  for p in (patch.object(studio.core,'ROOT',self.root),patch.object(studio,'PREFS',prefs),patch.object(studio,'PREFS_PATH',self.base/'preferences.json'),patch.object(studio,'JOBS',{}),patch.object(studio,'RELAY_TRASH',self.base/'trash'),patch.object(studio,'sessions',return_value=[]),patch.object(studio,'lookup',side_effect=lambda s:self.meta.get(s))):
   p.start();self.addCleanup(p.stop)
 def saved(self):return json.loads((self.base/'preferences.json').read_text(encoding='utf-8'))
 def test_rename_stores_title_in_preferences_only(self):
  before=self.file.read_bytes()
  self.assertEqual(studio.rename_session(SID,'  Nouveau   nom '),'Nouveau nom')
  self.assertEqual(self.saved()['sessionSettings'][SID]['title'],'Nouveau nom')
  self.assertEqual(self.saved()['sessionSettings'][SID]['model'],'claude-opus-5-5')
  self.assertEqual(self.file.read_bytes(),before,'the transcript must never change')
  studio.rename_session(SID,'');self.assertNotIn('title',studio.PREFS['sessionSettings'][SID])
 def test_rename_unknown_session_refused(self):
  with self.assertRaises(LookupError):studio.rename_session('00000000-0000-4000-8000-000000000000','x')
  with self.assertRaises(ValueError):studio.rename_session('../../etc','x')
 def test_delete_to_recycle_bin(self):
  got=[]
  def fake_recycle(paths):got.extend(paths);[shutil.rmtree(p) if p.is_dir() else p.unlink() for p in paths];return True
  with patch.object(studio,'recycle',side_effect=fake_recycle):r=studio.delete_session(SID)
  self.assertEqual(r['trash'],'recycle');self.assertIsNone(r['restore_id'])
  self.assertEqual([p.resolve() for p in got],[self.file.resolve(),(self.proj/SID).resolve()],'transcript and same-name folder')
  self.assertFalse(self.file.exists())
  ss=self.saved()['sessionSettings'];self.assertNotIn(SID,ss);self.assertNotIn('parent',ss[KID]);self.assertEqual(ss[KID]['title'],'Enfant')
  self.assertNotIn(SID,self.saved()['contextWindows'])
 def test_delete_fallback_trash_and_undo(self):
  with patch.object(studio,'recycle',return_value=False):r=studio.delete_session(SID)
  self.assertEqual(r['trash'],'relay');self.assertFalse(self.file.exists())
  self.assertTrue((self.base/'trash'/r['restore_id']/(SID+'.jsonl')).is_file())
  studio.restore_session(r['restore_id'])
  self.assertTrue(self.file.is_file());self.assertTrue((self.proj/SID/'subagents'/'a.jsonl').is_file())
  ss=studio.PREFS['sessionSettings'];self.assertEqual(ss[SID]['title'],'Ancien');self.assertEqual(ss[KID]['parent'],SID)
  self.assertEqual(studio.PREFS['contextWindows'][SID],400000)
 def test_delete_refused_while_running(self):
  studio.JOBS['j']=SimpleNamespace(sid=SID,done=False)
  with patch.object(studio,'recycle') as rec,self.assertRaises(RuntimeError):studio.delete_session(SID)
  rec.assert_not_called();self.assertTrue(self.file.exists())
 def test_path_outside_projects_refused(self):
  outside=self.base/'elsewhere';outside.mkdir();f=outside/(SID+'.jsonl');f.write_text('{}',encoding='utf-8')
  self.meta[SID]['file']=str(f)
  with patch.object(studio,'recycle') as rec,self.assertRaises(PermissionError):studio.delete_session(SID)
  rec.assert_not_called();self.assertTrue(f.exists())
  self.meta[SID]['file']=str(self.proj/'other.jsonl')
  with self.assertRaises(PermissionError):studio.delete_session(SID)
 def test_restore_rejects_bad_id(self):
  with self.assertRaises(ValueError):studio.restore_session('../x')

class SessionEndpointTests(unittest.TestCase):
 setUp=S.ServerTests.setUp;call=S.ServerTests.call
 def test_endpoints_need_token_and_origin(self):
  tok={'X-Relay-Token':studio.TOKEN}
  for path in ('/api/session-rename','/api/session-delete','/api/session-restore'):
   self.assertEqual(self.call('POST',path,{},{'id':SID})[0],403)
   self.assertEqual(self.call('POST',path,dict(tok,Origin='http://evil.com'),{'id':SID})[0],403)
 def test_delete_unknown_is_404(self):
  with patch.object(studio,'session_owned_file',side_effect=LookupError('Session introuvable.')):
   self.assertEqual(self.call('POST','/api/session-delete',{'X-Relay-Token':studio.TOKEN},{'id':SID})[0],404)

if __name__=='__main__':unittest.main()
