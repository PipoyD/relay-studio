import sys,unittest,hashlib,tempfile,io
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
import relay_update as u

class ReleaseTests(unittest.TestCase):
 def release(self,tag='v3.8',digest=None):
  data=b'fixture'; return {'tag_name':tag,'draft':False,'prerelease':False,'assets':[{'name':'Relay-Studio.exe','digest':digest or 'sha256:'+hashlib.sha256(data).hexdigest(),'size':len(data),'browser_download_url':f'https://github.com/{u.REPO}/releases/download/{tag}/Relay-Studio.exe'}]}
 def test_valid(self):self.assertEqual(u.select_release(self.release())['version'],'3.8')
 def test_old(self):self.assertIsNone(u.select_release(self.release('v3.7')))
 def test_prerelease(self):self.assertIsNone(u.select_release(dict(self.release(),prerelease=True)))
 def test_no_digest(self):self.assertTrue(u.select_release(self.release(digest='bad'))['unverified'])
 def test_wrong_url(self):
  d=self.release();d['assets'][0]['browser_download_url']='https://example.com/Relay-Studio.exe';self.assertTrue(u.select_release(d)['unverified'])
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
