"""RC14 Windows dependency diagnostics and explicit, allowlisted installation.

No shell commands, remote scripts or package IDs are accepted from the UI.
All installation happens only after a click in Relay Studio.
"""
import os
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

PACKAGES = {'claude': 'Anthropic.ClaudeCode', 'git': 'Git.Git'}
LINKS = {
    'claude': 'https://code.claude.com/docs/en/setup',
    'git': 'https://git-scm.com/downloads/win',
    'helper': 'https://github.com/PipoyD/relay-studio/releases',
    'winget': 'https://learn.microsoft.com/en-us/windows/package-manager/winget/',
}
CREATE_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def safe_detail(value):
    return re.sub(r'sk-ant-[A-Za-z0-9_-]{6,}', '[REDACTED API KEY]', str(value))[-8000:]


def _check(command, timeout=10):
    """Check that the tool actually runs, not merely that the executable exists."""
    if not command:
        return False, 'Executable not found in known installation locations or PATH.'
    try:
        p = subprocess.run(command, capture_output=True, text=True, timeout=timeout,
                           creationflags=CREATE_NO_WINDOW)
        output = ((p.stdout or '') + '\n' + (p.stderr or '')).strip()
        return p.returncode == 0, safe_detail(output if p.returncode == 0 else f'Exit code {p.returncode}: {output}')
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return False, safe_detail(type(exc).__name__ + ': ' + str(exc))


def _winget_path():
    value = shutil.which('winget.exe') or shutil.which('winget')
    if value:
        return value
    local = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / 'AppData/Local')))
    alias = local / 'Microsoft/WindowsApps/winget.exe'
    return str(alias) if alias.is_file() else None


class SetupManager:
    def __init__(self, claude_path, git_bash_path, helper_path, python_works):
        self.claude_path = claude_path
        self.git_bash_path = git_bash_path
        self.helper_path = helper_path
        self.python_works = python_works
        self._lock = threading.RLock()
        self._snapshot = {'checked': False, 'busy': False, 'phase': '',
                          'error': '', 'log': [], 'components': {}}

    def snapshot(self):
        with self._lock:
            data = self._snapshot
            return {**data, 'components': {k: dict(v) for k, v in data['components'].items()},
                    'log': list(data['log'])}

    def _set(self, **fields):
        with self._lock:
            self._snapshot.update(fields)

    def scan(self):
        claude = self.claude_path()
        claude_ok, claude_version = _check([claude, '--version'] if claude else [])
        git = self.git_bash_path()
        git_ok, git_version = _check([git, '--version'] if git else [])
        helper = self.helper_path()
        if getattr(sys, 'frozen', False):
            helper_ok, helper_message = _check([str(helper), '--self-test'] if helper and Path(helper).is_file() else [])
            helper_ok = helper_ok and helper_message.startswith('OK')
            python_required = False
        else:
            helper_ok = self.python_works()
            helper_message = 'Source mode: Python 3 is required' if helper_ok else 'Python 3 is unavailable or broken'
            python_required = True
        winget = _winget_path()
        winget_ok, winget_version = _check([winget, '--version'] if winget else [])
        items = {
            'claude': {'ok': claude_ok, 'required': True, 'path': claude,
                       'detail': claude_version, 'url': LINKS['claude']},
            'git': {'ok': git_ok, 'required': True, 'path': git,
                    'detail': git_version, 'url': LINKS['git']},
            'helper': {'ok': helper_ok, 'required': True,
                       'path': str(helper) if helper else None,
                       'detail': helper_message, 'url': LINKS['helper'],
                       'bundled': not python_required},
            'winget': {'ok': winget_ok, 'required': False, 'path': winget,
                       'detail': winget_version, 'url': LINKS['winget']},
        }
        ready = all(row['ok'] for row in items.values() if row['required'])
        with self._lock:
            self._snapshot.update({'checked': True, 'ok': ready, 'components': items})
        return self.snapshot()

    def start_scan(self):
        with self._lock:
            if self._snapshot['busy']:
                raise RuntimeError('A dependency operation is already running.')
            self._snapshot.update({'busy': True, 'phase': 'Scanning', 'error': '', 'log': []})
        def run():
            try:
                self.scan()
            except Exception as exc:
                self._set(error=safe_detail(type(exc).__name__ + ': ' + str(exc)))
            finally:
                self._set(busy=False, phase='')
        threading.Thread(target=run, daemon=True).start()
        return self.snapshot()

    def install(self, names, mode='install'):
        if (not isinstance(names, list) or not names or len(names) > len(PACKAGES)
                or any(not isinstance(n, str) or n not in PACKAGES for n in names)
                or len(set(names)) != len(names)):
            raise ValueError('Choose one or more supported dependencies.')
        if mode not in ('install', 'repair'):
            raise ValueError('Unsupported setup action.')
        winget = _winget_path()
        if not winget:
            raise RuntimeError('WinGet is unavailable. Use the official installation links.')
        with self._lock:
            if self._snapshot['busy']:
                raise RuntimeError('A dependency operation is already running.')
            self._snapshot.update({'busy': True, 'phase': 'Preparing', 'error': '', 'log': []})
        def run():
            log = []
            try:
                for name in names:
                    package_id = PACKAGES[name]
                    self._set(phase=('Repairing ' if mode == 'repair' else 'Installing ') + name)
                    cmd = [winget, mode, '--id', package_id, '--exact',
                           '--source', 'winget', '--accept-package-agreements', '--accept-source-agreements',
                           '--disable-interactivity', '--silent']
                    try:
                        result = subprocess.run(cmd, capture_output=True, text=True,
                                                timeout=900, creationflags=CREATE_NO_WINDOW)
                        message = ((result.stdout or '') + '\n' + (result.stderr or '')).strip()
                        detail = safe_detail(f'WinGet exit code {result.returncode} (0x{result.returncode & 0xffffffff:08X})\n{message}')
                        log.append({'component': name, 'ok': result.returncode == 0,
                                    'message': detail})
                    except (OSError, ValueError, subprocess.SubprocessError) as exc:
                        log.append({'component': name, 'ok': False, 'message': safe_detail(type(exc).__name__ + ': ' + str(exc))})
                    self._set(log=list(log))
                self._set(phase='Verifying')
                self.scan()
                failed = [x['component'] for x in log if not x['ok']]
                if failed:
                    self._set(error='\n'.join(x['component'] + ': ' + x['message'] for x in log if not x['ok']))
            except Exception as exc:
                self._set(error=safe_detail(type(exc).__name__ + ': ' + str(exc)))
            finally:
                self._set(busy=False, phase='', log=list(log))
        threading.Thread(target=run, daemon=True).start()
        return self.snapshot()
