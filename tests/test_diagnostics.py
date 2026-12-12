import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
from relay_diagnostics import describe, http_error
from relay_setup import safe_detail

class DiagnosticsTests(unittest.TestCase):
 def test_distinct_causes(self):
  cases={'apiKeyHelper failed: ImportError':'KEY_HELPER','invalid x-api-key':'API_KEY','credit balance is too low':'CREDITS','rate_limit_error':'RATE_LIMIT','workspace invalid':'WORKSPACE','ModuleNotFoundError: email.parser':'DEPENDENCY','Connection refused':'NETWORK','[WinError 32] sharing violation':'FILESYSTEM','[WinError 112]':'DISK','No conversation found':'SESSION','overloaded_error':'UPSTREAM','unknown fixture':'UNCLASSIFIED'}
  for message,code in cases.items():
   with self.subTest(message=message):
    d=describe(message);self.assertEqual(d['code'],code);self.assertEqual(d['detail'],message);self.assertTrue(d['hint_en'])
 def test_upstream_body_and_request_id(self):
  e=urllib.error.HTTPError('https://api.anthropic.com/v1/models',401,'Unauthorized',{},io.BytesIO(json.dumps({'error':{'type':'authentication_error','message':'invalid x-api-key'},'request_id':'req_fixture'}).encode()))
  detail=http_error(e);self.assertIn('HTTP 401',detail);self.assertIn('invalid x-api-key',detail);self.assertIn('req_fixture',detail);self.assertEqual(describe(detail)['code'],'API_KEY')
 def test_setup_key_redaction(self):
  self.assertNotIn('sk-ant-secret-example',safe_detail('failure sk-ant-secret-example'))
if __name__=='__main__':unittest.main()
