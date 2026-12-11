<p align="center"><img src="assets/relay-logo.png" alt="Relay Studio" width="96"></p>

# Relay Studio

A Windows desktop workspace for Claude Code. Bring your own Anthropic API key, pick up existing local conversations and manage several development sessions from one interface.

**Development status:** 3.7 is being tested. Public downloads will appear in [Releases](https://github.com/PipoyD/relay-studio/releases) once the build is approved.

## What you can do

- Browse local projects, conversations and nested sessions. A persistent local metadata index speeds up subsequent launches; transcripts are not duplicated or modified.
- Resume work with Claude Code, including supported skills, plugins and MCP tools.
- Track active sessions, tool activity, questions and image previews. Adaptive polling and bounded inactive history caches reduce background work. Eco, Balanced and Performance profiles control local refresh intervals and session concurrency. Eco runs newly launched Claude Code processes below normal Windows priority; model and reasoning are unchanged. The local resource panel reports only Relay’s backend CPU and memory.
- Send messages between sessions and resume agents automatically within configured limits. Return reports can reach an established requesting session across worktrees; unrelated cross-project launches require the corresponding Full Access preference.
- Choose your model and reasoning effort. Relay does not downgrade them to reduce costs. Inspect context and request native compaction with optional focus instructions.
- Store multiple personal API keys in priority order, with safe fallback before execution and a visible blocked status when credits run out. Tasks that have already started are not replayed automatically.
- Track estimated daily spending, cache usage and tokens in the PC's local time zone. Daily history survives restarts and updates. Set independent rolling spending and concurrency limits.
- Use the English interface by default, switch to French in Settings, and configure keyboard shortcuts.

## Getting started

Relay requires Windows, [Claude Code](https://code.claude.com/docs/en/setup), Python 3.11 or later, and your own [Anthropic Console](https://platform.claude.com/) API key. A workspace ID may also be required.

To run the current source, clone the repository and open PowerShell in its root:

```powershell
python -m pip install -r requirements.txt
./scripts/run.ps1
```

To build the Windows executable locally:

```powershell
./scripts/build.ps1
```

The executable is written to `dist/`. Claude Code and Python remain external dependencies.

## Updates

Relay checks the repository's stable GitHub releases. An optional setting downloads verified updates automatically. Installation requires a restart and will only proceed when no session or queued task is active. The Windows executable asset must have a SHA-256 digest published by GitHub. Relay keeps a previous executable as a backup.

## Privacy and billing

Your conversations, settings, usage history and saved API credentials stay on your machine. Saved keys use Windows Credential Manager and a DPAPI-encrypted backup. Relay uses the installed Claude Code executable and does not collect Claude.ai login tokens. Each user pays for their own API usage.

The spending figures are estimates, not invoices. Requests already in flight can exceed an estimated limit. Check Anthropic Console for actual billing. Full Access allows local tool execution, including file changes, so use it only in trusted projects. Fallback keys are intended for authorized credentials, not for evading provider restrictions.

Relay Studio is an independent project. It is not affiliated with or endorsed by Anthropic. Use of Claude is subject to [Anthropic's terms](https://www.anthropic.com/legal) and the [Claude Code authentication requirements](https://code.claude.com/docs/en/legal-and-compliance). No Claude Code binaries are redistributed.

## Project layout

```text
assets/          App icon and artwork
scripts/         Development and build scripts
src/relay_studio/ Application source and interface
tests/           Local tests
```

## License

[MIT](LICENSE)
