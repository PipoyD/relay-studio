import sys,unittest
from unittest.mock import patch,Mock
from types import SimpleNamespace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'/'relay_studio'))
from relay_tray import WindowLifecycle
import studio
class TrayTests(unittest.TestCase):
 def test_no_window_at_start_is_not_close(self):
  state=WindowLifecycle();self.assertIsNone(state.observe(0,0,100));self.assertIsNone(state.observe(0,0,200))
 def test_minimize_restore_and_close(self):
  s=WindowLifecycle();self.assertIsNone(s.observe(1,0,1));self.assertEqual(s.observe(1,1,2),'minimized');self.assertIsNone(s.observe(1,1,3));self.assertEqual(s.observe(1,0,4),'restored');self.assertIsNone(s.observe(0,0,5));self.assertEqual(s.observe(0,0,8),'closed');self.assertIsNone(s.observe(0,0,9));self.assertEqual(s.observe(1,0,10),'restored')
 def test_transient_loss_and_multiple_windows(self):
  s=WindowLifecycle();s.observe(2,0,0);self.assertIsNone(s.observe(2,1,1));self.assertIsNone(s.observe(0,0,2));self.assertIsNone(s.observe(1,0,3));self.assertIsNone(s.observe(0,0,4));self.assertIsNone(s.observe(0,0,6))
 def test_prefs(self):
  self.assertEqual(studio.clean_preferences({'closeBehavior':'quit','trayNotifications':False}),{'closeBehavior':'quit','trayNotifications':False});self.assertEqual(studio.clean_preferences({'closeBehavior':'invalid'}),{})
 def test_shutdown_counts_only_actual_jobs(self):
  with patch.object(studio,'JOBS',{'old':SimpleNamespace(done=True)}),patch.object(studio,'AUTO_WAIT',{}),patch.object(studio,'SETUP',None):
   self.assertEqual(studio.shutdown_status(),{'active':0,'queued':0,'setup_busy':False,'busy':False})
  with patch.object(studio,'JOBS',{'active':SimpleNamespace(done=False)}),patch.object(studio,'AUTO_WAIT',{'queued':{}}),patch.object(studio,'SETUP',None):
   self.assertEqual(studio.shutdown_status()['active'],1)
   self.assertEqual(studio.shutdown_status()['queued'],1)
 def test_close_only_native_workspace(self):
  gui=Mock();con=SimpleNamespace(WM_CLOSE=16)
  with patch.object(studio,'win32gui',gui),patch.object(studio,'win32con',con),patch.object(studio,'relay_windows',return_value=[123]),patch.object(studio,'NATIVE_WORKSPACE',False):
   studio.close_workspace_windows();gui.PostMessage.assert_not_called()
  with patch.object(studio,'win32gui',gui),patch.object(studio,'win32con',con),patch.object(studio,'relay_windows',return_value=[123]),patch.object(studio,'NATIVE_WORKSPACE',True):
   studio.close_workspace_windows();gui.PostMessage.assert_called_once_with(123,16,0,0)
 def test_finish_exit_closes_workspace_and_server(self):
  server=Mock()
  with patch.object(studio,'close_workspace_windows') as close,patch.object(studio,'flush_session_settings') as flush,patch.object(studio.time,'sleep'):
   studio.finish_exit(server);flush.assert_called_once();close.assert_called_once();server.shutdown.assert_called_once()
if __name__=='__main__':unittest.main()
