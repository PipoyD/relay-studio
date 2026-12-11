import sys,unittest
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
if __name__=='__main__':unittest.main()
