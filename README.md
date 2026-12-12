<p align="center"><img src="assets/relay-logo.png" alt="Relay Studio" width="96"></p>

# Relay Studio

[English](README.md) | [Français](README.fr.md)

A Windows desktop workspace for Claude Code. Bring your own Anthropic API key, pick up existing local conversations and manage several development sessions from one interface.

**Development status:** 3.7.0 RC13 is the latest published release candidate. RC14 is in development and not yet released. Download available builds from [Releases](https://github.com/PipoyD/relay-studio/releases). Release candidates are intended for testing, not production use.

## What you can do

- Browse local projects, conversations and nested sessions. A persistent local metadata index speeds up subsequent launches; transcripts are not duplicated or modified.
- Resume work with Claude Code, including supported skills, plugins and MCP tools.
- Track active sessions, tool activity, questions and image previews. Drafts remain isolated by conversation. Unsent and unconfirmed messages can be recovered after restart, without automatic replay. Adaptive polling and bounded inactive history caches reduce background work. Eco, Balanced and Performance profiles control local refresh intervals independently of session concurrency. Eco runs newly launched Claude Code processes below normal Windows priority; model and reasoning are unchanged. The local resource panel reports only Relay’s backend CPU and memory.
- Send messages between sessions and resume agents automatically within configured limits. Return reports can reach an established requesting session across worktrees; unrelated cross-project launches require the corresponding Full Access preference.
- Choose your model and reasoning effort. Relay does not downgrade them to reduce costs. See recent context usage, set a native automatic compaction threshold per session or globally, and request native compaction with optional focus instructions.
- Store multiple personal API keys in priority order, with safe fallback before execution and a visible blocked status when credits run out. Tasks that have already started are not replayed automatically.
- Track estimated daily spending, cache usage and tokens in the PC's local time zone. Daily history survives restarts and updates. Set independent rolling spending and concurrency limits, including a safety reserve. Relay reduces the native request budget and blocks new turns at the configured threshold.
- Manage conversations with rename, search, Markdown export and session branching. Edit a sent message without modifying the original transcript; preview supported file reversions and confirm before applying them.
- Answer questions and tool permissions directly above the composer. Review queued messages, sub-agent progress, task lists and file diffs; use slash commands and open files in Explorer.
- Use the English interface by default, switch to French in Settings, and configure keyboard shortcuts. The Windows notification area lets you reopen Relay while it works in the background. Choose whether closing the window keeps Relay running or quits after active work finishes.

## Installation

**Windows 10 or 11 (64-bit)** is the target platform. Relay requires [Claude Code](https://code.claude.com/docs/en/setup), [Git for Windows](https://git-scm.com/download/win) and your own [Anthropic API key](https://platform.claude.com/). RC14 checks these requirements at launch and offers explicit, user-approved installation using WinGet, or links to the official installer. The packaged RC14 app bundles its own standalone authentication/MCP helper, so **Python is no longer needed by end users**. Python 3.11+ is still required to build or run Relay from source. Relay uses Microsoft Edge for its desktop window.

1. Download the Windows executable from [Releases](https://github.com/PipoyD/relay-studio/releases). RC14 is not yet published; the setup assistant described below is part of the RC14 development branch.
2. Launch Relay Studio. On RC14, review the first-run component scan and choose whether to install missing components. The app does not download or install software without confirmation. Then open Settings and enter your API key and, if required, its workspace ID.
3. Choose a working folder, set a spending limit and start or resume a session.

For detailed prerequisites, troubleshooting, source installation and build instructions, see the [installation guide](docs/INSTALLATION.md).

## Develop from source

```powershell
python -m pip install -r requirements.txt
./scripts/run.ps1
```

To build the Windows executable:

```powershell
python -m pip install -r requirements-build.txt
./scripts/build.ps1
```

The executable is written to `dist/`. Claude Code and Git remain external requirements; the packaged RC14 helper no longer needs system Python. See the [installation guide](docs/INSTALLATION.md) for verification and update instructions.

## Updates

One backend owns the local data directory at a time. Launching Relay again reopens the existing workspace instead of creating independent budget reservations. Quit Relay before switching builds. You can wait for active sessions to finish or explicitly stop them before exiting.

Relay checks GitHub releases using the configured stable or test channel. Release candidates default to the test channel. An optional setting downloads verified updates automatically. Installation requires a restart and will only proceed when no session or queued task is active. The Windows executable asset must have a SHA-256 digest published by GitHub. Relay keeps a previous executable as a backup.

## Privacy and billing

Your conversations, settings, usage history, recoverable messages and saved API credentials stay on your machine. Recoverable message bodies (including attached images) are stored locally until they are successfully handled or marked resolved. Saved keys use Windows Credential Manager and a DPAPI-encrypted backup. Relay passes the key to Claude Code through its key helper instead of placing it directly in the child process environment. Relay uses the installed Claude Code executable and does not collect Claude.ai login tokens. Each user pays for their own API usage.

The spending figures are estimates, not invoices. Requests already in flight can exceed an estimated limit. Check Anthropic Console for actual billing. Full Access allows local tool execution, including file changes, so use it only in trusted projects. Fallback keys are intended for authorized credentials, not for evading provider restrictions.

Relay Studio is an independent project. It is not affiliated with or endorsed by Anthropic. Use of Claude is subject to [Anthropic's terms](https://www.anthropic.com/legal) and the [Claude Code authentication requirements](https://code.claude.com/docs/en/legal-and-compliance). No Claude Code binaries are redistributed.

## Project layout

```text
assets/          App icon and artwork
docs/            Installation and troubleshooting
scripts/         Development and build scripts
src/relay_studio/ Application source and interface
tests/           Local tests
```

## Workspace controls

The context ring beside Send opens per-session context and compaction settings. The Usage panel displays daily estimated costs, the rolling budget and session spending; raw token counts, history and PC resource diagnostics are expandable. Integrations are grouped by skill category and type, with local search.

## License

[MIT](LICENSE)
