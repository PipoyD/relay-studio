# Installing Relay Studio

English | [Français](INSTALLATION.fr.md)

This guide applies to Relay Studio 3.7.1 on 64-bit Windows.

## Prerequisites

| Requirement | Why it is needed |
| --- | --- |
| Windows 10 or 11, 64-bit | Desktop runtime, credentials, notifications and file integration. Windows 11 is the currently tested platform. |
| [Claude Code](https://code.claude.com/docs/en/setup) | Runs the development agent and tools. 3.7.1 can offer installation via WinGet. |
| [Git for Windows](https://git-scm.com/download/win) | Git operations and Git Bash used by Claude Code. |
| [Python 3.11+](https://www.python.org/downloads/windows/) | Only required for development or running from source. 3.7.1 bundles a standalone helper; packaged end-user builds do not need a separate Python installation. |
| Microsoft Edge | Recommended for the desktop app window. Without it, Relay may open in a regular browser and desktop lifecycle controls may be unavailable. |
| [Anthropic Console](https://platform.claude.com/) API key | API access and credits. An organization workspace ID may be needed for keys not scoped to a workspace. |

3.7.1 automatically scans for Claude Code and Git Bash on launch. Confirm installation in the app if components are missing. If WinGet is unavailable, the app provides official installation links. To diagnose manually, open a fresh PowerShell window and check:

```powershell
claude --version
git --version
```

If a command is not recognized, check the corresponding installation and PATH, then open a fresh terminal. Do not copy credentials into command history or public issue reports.

## Use the Windows executable

1. Open [Releases](https://github.com/PipoyD/relay-studio/releases) and choose an available version. To try a release candidate, select a pre-release.
2. Download its `Relay-Studio-*.exe` asset. Compare its SHA-256 with the digest shown on GitHub:

   ```powershell
   Get-FileHash -Algorithm SHA256 .\Relay-Studio-3.7.1.exe
   ```

3. Run the executable. It is portable and currently unsigned; Windows may display a security warning. Only run a build if you trust its source and have verified its checksum. There is no need to install the packages in `requirements.txt` for the packaged app.
4. Review the system scan and install missing components if prompted. You can reopen it from Settings. Then enter your API key, add the workspace ID when required, and test the connection. Optionally select the Windows credential vault to retain the key across restarts.
5. Choose a working folder, model and reasoning effort. Set a budget per request and a rolling spending cap before enabling automatic session delegation.

Relay uses existing local Claude Code conversations where available. New conversations and API requests use your own authorized Anthropic credentials and incur usage charges. Estimates shown by Relay are not invoices.

## Updates and local data

Use Settings to select the **Stable** or **Test** update channel. Release candidates default to Test. Updates are checksum-verified against the GitHub asset digest; a previous executable is kept as a backup. Wait until sessions and queued tasks are idle before installing an update.

To switch manually, quit Relay cleanly first, including its notification-area process, and launch the new executable. If upgrading from an old RC, close any leftover Edge workspace manually once; newer builds close their own dedicated workspace on quit and update. A local connection error is not proof of active sessions. The API credentials (when saved), preferences, usage ledger and recoverable messages are stored under the local Windows user profile, not beside the executable. Do not delete `%LOCALAPPDATA%\RelayStudio` if you want to keep those records. Existing Claude Code transcripts remain under Claude's own configuration directory.

## Build or run the source

Clone the repository, then create an isolated Python environment:

```powershell
git clone https://github.com/PipoyD/relay-studio.git
cd relay-studio
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
.\scripts\run.ps1
```

If PowerShell prevents script activation, use the virtual environment directly rather than changing system-wide policy, for example `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`. Set up the environment for the scripts using your normal terminal settings.

For the packaged executable, install the build dependencies and run the build:

```powershell
python -m pip install -r requirements-build.txt
.\scripts\build.ps1
```

The generated executable is in `dist/`. The build script generates both language bundles and Windows version metadata automatically. Runtime dependencies are in `requirements.txt`; build-only PyInstaller is in `requirements-build.txt`. RC13 was built with CustomTkinter 5.2.2, Pillow 10.4.0, pywin32 311 and PyInstaller 6.21.0.

### Run the tests

```powershell
.\scripts\prepare.ps1
python -m unittest discover -s tests
```

Node.js is optional for syntax checks of the generated JavaScript. No paid API request is needed for the offline tests.

## Troubleshooting

- **Claude Code not found:** verify `claude --version` in a new terminal. Install it through the official setup guide if unavailable.
- **Git or Claude Code not found:** use Settings > System setup & repair, or follow the official installation links. Restart Relay if Windows has not refreshed PATH. Python is only needed in source mode.
- **Workspace ID required / API 400:** find the workspace ID in Anthropic Console, or use a key scoped to the intended workspace.
- **Credits exhausted:** check Anthropic Console. Relay blocks affected requests; configure only credentials you are authorized to use.
- **Folder not found:** select an existing project folder. Moved or deleted worktrees may prevent resuming a session.
- **Update unavailable:** check the update channel and confirm the release includes a Windows asset and a SHA-256 digest.
- **App remains running when closed:** check the interface close behavior and the Windows notification area. Active work can delay shutdown.

For bug reports, include the Relay version, Windows version, reproduction steps and redacted errors. Do not share API keys, workspace credentials, private conversation logs or project files.
