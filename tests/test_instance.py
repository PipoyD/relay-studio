import sys,tempfile,unittest,os,json,threading,urllib.request,urllib.error
from pathlib import Path
from unittest.mock import patch,Mock
from io import BytesIO
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
import studio
from relay_instance import InstanceLock
from relay_outbox import Outbox

class InstanceTests(unittest.TestCase):
 def test_only_one_owner(self):
  with tempfile.TemporaryDirectory() as d:
   first=InstanceLock(d);second=InstanceLock(d)
   self.assertTrue(first.acquire())
   try:self.assertFalse(second.acquire())
   finally:first.release()
   self.assertTrue(second.acquire());second.release()
 def test_dpapi_rendezvous_is_not_plaintext(self):
  if os.name!='nt':self.skipTest('Windows DPAPI')
  with tempfile.TemporaryDirectory() as d:
   instance=InstanceLock(d);self.assertTrue(instance.acquire());token='a'*32
   try:
    self.assertTrue(instance.publish(12345,token,os.getpid()))
    self.assertNotIn(token.encode(),instance.route.read_bytes())
    self.assertEqual(InstanceLock(d).read_route()['port'],12345)
   finally:instance.release()
   self.assertFalse(instance.route.exists())

 def test_build_identity_fallback(self):
  opener=Mock();opener.open.return_value=BytesIO(b'<html><title>Relay Studio 3.7 RC3</title></html>')
  self.assertEqual(studio.instance_build({},opener,'http://127.0.0.1:1234'),'3.7 RC3')
  self.assertEqual(studio.instance_build({'build':studio.BUILD_LABEL},opener,'http://127.0.0.1:1234'),studio.BUILD_LABEL)
 def test_old_build_does_not_reopen(self):
  instance=Mock();instance.read_route.return_value={'port':1234,'pid':10,'token':'a'*32}
  opener=Mock();opener.open.return_value=BytesIO(json.dumps({'pid':10,'product':'Relay Studio','build':'3.7 RC3'}).encode())
  with patch.object(studio.urllib.request,'build_opener',return_value=opener),patch.object(studio,'instance_notice') as notice,patch.object(studio,'open_workspace') as launch:
   studio.reopen_instance(instance);launch.assert_not_called();self.assertIn('3.7 RC3',notice.call_args.args[0]);self.assertIn(studio.BUILD_LABEL,notice.call_args.args[0])
 def test_same_build_reopens(self):
  instance=Mock();instance.read_route.return_value={'port':1234,'pid':10,'token':'a'*32}
  opener=Mock();opener.open.return_value=BytesIO(json.dumps({'pid':10,'product':'Relay Studio','build':studio.BUILD_LABEL}).encode())
  with patch.object(studio.urllib.request,'build_opener',return_value=opener),patch.object(studio,'instance_notice') as notice,patch.object(studio,'open_workspace') as launch:
   studio.reopen_instance(instance);launch.assert_called_once();notice.assert_not_called()

class LocalHTTPTests(unittest.TestCase):
 def test_outbox_authentication_and_metadata(self):
  with tempfile.TemporaryDirectory() as d:
   out=Outbox(Path(d)/'outbox');mid=out.put('s','j',[{'type':'text','text':'fixture private body'}])
   with patch.object(studio,'OUTBOX',out),patch.object(studio,'JOBS',{}),patch.object(studio,'AUTO_WAIT',{}),patch.object(studio,'UPDATING',False):
    server=studio.ThreadingHTTPServer(('127.0.0.1',0),studio.Handler)
    t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
    studio.PORT=server.server_address[1];base='http://127.0.0.1:'+str(server.server_address[1])
    try:
     with self.assertRaises(urllib.error.HTTPError) as err:urllib.request.urlopen(base+'/api/outbox',timeout=2)
     self.assertEqual(err.exception.code,403)
     def req(path,data=None):
      r=urllib.request.Request(base+path,data=None if data is None else json.dumps(data).encode(),headers={'X-Relay-Token':studio.TOKEN,'Content-Type':'application/json'})
      with urllib.request.urlopen(r,timeout=2) as f:return json.load(f)
     rows=req('/api/outbox');self.assertEqual(rows[0]['id'],mid);self.assertNotIn('content',rows[0])
     self.assertEqual(req('/api/outbox-message?id='+mid)['content'][0]['text'],'fixture private body')
     job=studio.Job({'budget':1});studio.JOBS[job.id]=job
     with self.assertRaises(urllib.error.HTTPError) as err:req('/api/shutdown',{})
     self.assertEqual(err.exception.code,409)
     job.done=True
     self.assertTrue(req('/api/shutdown',{})['ok'])
    finally:
     server.shutdown();server.server_close();t.join(timeout=3)
if __name__=='__main__':unittest.main()
