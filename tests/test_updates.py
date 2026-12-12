import sys,unittest,hashlib,tempfile,io,json
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
import relay_update as u

class ReleaseTests(unittest.TestCase):
 def setUp(self):
  p=patch.object(u,'VERSION','3.7.0-rc.14');p.start();self.addCleanup(p.stop)
 def test_stable_patch_upgrades_rc(self):
  self.assertEqual(u.select_release(self.release('v3.7.1'),'stable')['version'],'3.7.1')
  with patch.object(u,'VERSION','3.7.1'):
   self.assertIsNone(u.select_release(self.release('v3.7.0-rc.14'),'test'))
   self.assertIsNone(u.select_release(self.release('v3.7.1'),'stable'))
   self.assertEqual(u.select_release(self.release('v3.7.2'),'stable')['version'],'3.7.2')
 def release(self,tag='v3.8',digest=None):
  data=b'fixture'; return {'tag_name':tag,'draft':False,'prerelease':False,'assets':[{'name':'Relay-Studio.exe','digest':digest or 'sha256:'+hashlib.sha256(data).hexdigest(),'size':len(data),'browser_download_url':f'https://github.com/{u.REPO}/releases/download/{tag}/Relay-Studio.exe'}]}
 def test_valid(self):self.assertEqual(u.select_release(self.release())['version'],'3.8')
 def test_old(self):self.assertIsNone(u.select_release(self.release('v3.7.0-rc.7'),'test'))
 def test_rc_order(self):
  self.assertLess(u.version_tuple('v3.7.0-rc.8'),u.version_tuple('v3.7.0-rc.9'));self.assertLess(u.version_tuple('v3.7.0-rc.9'),u.version_tuple('v3.7.0'))
 def test_channels(self):
  rc=dict(self.release('v3.7.0-rc.99'),prerelease=True)
  self.assertIsNone(u.select_release(rc,'stable'));self.assertEqual(u.select_release(rc,'test')['label'],'3.7.0 RC99')
 def test_best_release(self):
  items=[dict(self.release('v3.7.0-rc.9'),prerelease=True),self.release('v3.8'),dict(self.release('v3.9.0-rc.1'),prerelease=True)]
  self.assertEqual(u.best_release(items,'stable')['version'],'3.8');self.assertEqual(u.best_release(items,'test')['version'],'3.9.0-rc.1')
 def test_exe_name(self):self.assertEqual(u.exe_name('v3.7.0-rc.8'),'Relay-Studio-3.7.0-RC8.exe');self.assertEqual(u.exe_name('3.7.0'),'Relay-Studio-3.7.0.exe')
 def test_readable_asset(self):
  d=self.release('v3.8');d['assets'][0]['name']='Relay-Studio-3.8.0.exe';d['assets'][0]['browser_download_url']='https://github.com/'+u.REPO+'/releases/download/v3.8/Relay-Studio-3.8.0.exe'
  self.assertNotIn('unverified',u.select_release(d))
 def test_prerelease(self):self.assertIsNone(u.select_release(dict(self.release(),prerelease=True)))
 def test_no_digest(self):self.assertTrue(u.select_release(self.release(digest='bad'))['unverified'])
 def test_wrong_url(self):
  d=self.release();d['assets'][0]['browser_download_url']='https://example.com/Relay-Studio.exe';self.assertTrue(u.select_release(d)['unverified'])
 def test_refresh_replaces_cached_rc_with_new_patch(self):
  with tempfile.TemporaryDirectory() as tmp:
   m=u.Updates(tmp)
   with patch.object(u,'VERSION','3.7.0-rc.13'):
    rc=dict(self.release('v3.7.0-rc.14'),prerelease=True)
    m.info=u.select_release(rc,'test');m.path=Path(tmp)/'old.exe';m.state='ready'
    m.path.write_bytes(b'fixture')
    response=io.BytesIO(json.dumps([rc,self.release('v3.7.2')]).encode())
    with patch.object(u.urllib.request,'urlopen',return_value=response):
     result=m.check('test')
    self.assertEqual(result['release']['version'],'3.7.2')
    self.assertEqual(result['state'],'available')
    self.assertIsNone(m.path)
 def test_failed_check_clears_stale_ready_state(self):
  with tempfile.TemporaryDirectory() as tmp:
   m=u.Updates(tmp);m.info=u.select_release(self.release());m.path=Path(tmp)/'old.exe';m.state='ready'
   with patch.object(u.urllib.request,'urlopen',side_effect=OSError('offline')):
    result=m.check()
   self.assertEqual(result['state'],'error');self.assertIsNone(result['release']);self.assertIsNone(m.path)
 def test_latest_release_no_downgrade(self):
  with patch.object(u,'VERSION','3.7.2'):
   self.assertIsNone(u.best_release([self.release('v3.7.1'),self.release('v3.7.0-rc.14')],'test'))
 def test_hash_download(self):
  class Response(io.BytesIO):
   def geturl(self):return 'https://release-assets.githubusercontent.com/fixture'
  with tempfile.TemporaryDirectory() as tmp:
   m=u.Updates(tmp);m.info=u.select_release(self.release());m.state='available'
   with patch.object(u.urllib.request,'urlopen',return_value=Response(b'fixture')):self.assertEqual(m.download()['state'],'ready')
   self.assertEqual(m.path.read_bytes(),b'fixture')
 def test_corrupt_download(self):
  class Response(io.BytesIO):
   def geturl(self):return 'https://release-assets.githubusercontent.com/fixture'
  with tempfile.TemporaryDirectory() as tmp:
   m=u.Updates(tmp);m.info=u.select_release(self.release());m.state='available'
   with patch.object(u.urllib.request,'urlopen',return_value=Response(b'corrupt')):self.assertEqual(m.download()['state'],'error')
   self.assertIsNone(m.path)
if __name__=='__main__':unittest.main()
