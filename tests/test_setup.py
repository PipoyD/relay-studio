import os
import sys
import subprocess
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src' / 'relay_studio'))
import relay_setup
import studio


class SetupTests(unittest.TestCase):
    def make_manager(self):
        return relay_setup.SetupManager(
            lambda: 'C:/claude.exe',
            lambda: 'C:/Git/bin/bash.exe',
            lambda: Path('C:/Relay/relay_bridge_helper.exe'),
            lambda: True)

    def test_scan_reports_component_health(self):
        manager = self.make_manager()
        def fake_check(args, timeout=10):
            if args[0].endswith('winget.exe'):
                return True, 'v1.9'
            return True, 'version ok'
        with patch.object(relay_setup, '_check', side_effect=fake_check), \
             patch.object(relay_setup, '_winget_path', return_value='C:/winget.exe'):
            state = manager.scan()
        self.assertTrue(state['checked'])
        self.assertTrue(state['ok'])
        self.assertTrue(state['components']['claude']['ok'])
        self.assertTrue(state['components']['git']['ok'])
        self.assertTrue(state['components']['helper']['ok'])
        self.assertTrue(state['components']['winget']['ok'])

    def test_scan_is_read_only(self):
        manager = self.make_manager()
        with patch.object(relay_setup.subprocess, 'run') as command, \
             patch.object(relay_setup, '_winget_path', return_value=None):
            manager.scan()
        self.assertTrue(all('install' not in call.args[0] and 'repair' not in call.args[0]
                            for call in command.call_args_list))

    def test_install_rejects_untrusted_package_names(self):
        manager = self.make_manager()
        for bad in ([], ['python'], ['../../foo'], ['git', 'git'], ['git', 'claude', 'other'], 'git'):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    manager.install(bad)

    def test_source_mode_helper_does_not_depend_on_bundled_executable(self):
        manager = self.make_manager()
        with patch.object(relay_setup, '_check', return_value=(False, '')), \
             patch.object(relay_setup, '_winget_path', return_value=None):
            state = manager.scan()
        self.assertTrue(state['components']['helper']['ok'])
        self.assertFalse(state['components']['claude']['ok'])

    def test_frozen_helper_command_uses_bundled_console_exe(self):
        with patch.object(studio.sys, 'frozen', True, create=True):
            cmd = studio.key_helper_command('python.exe', Path('relay_bridge.py'))
        self.assertIn('relay_bridge_helper.exe', cmd)
        self.assertIn('--key', cmd)
        self.assertNotIn('python.exe', cmd)

    def test_bridge_self_test(self):
        bridge = Path(__file__).resolve().parents[1] / 'src' / 'relay_studio' / 'relay_bridge.py'
        result = subprocess.run([sys.executable, str(bridge), '--self-test'],
                                capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'OK')


if __name__ == '__main__':
    unittest.main()
