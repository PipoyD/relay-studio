# Relay Studio

**A local desktop workspace for Claude Code and the Anthropic API.**

Relay Studio gives independent developers a graphical interface for managing local Claude Code conversations, projects and concurrent work sessions on Windows. It runs the official Claude Code executable installed on your computer.

> **Status:** Working development build (3.7). Public installation builds will be released only after validation.

## Features

- Resume existing local Claude Code sessions, with project and conversation hierarchies.
- Stream responses, tool operations, permission requests and image previews.
- Use supported local Claude Code settings, skills, plugins and MCP integrations.
- Send inter-session notes, queue tasks and resume same-project sessions automatically in Full Access mode, subject to configurable limits.
- Select available models and reasoning effort without automatic quality downgrades.
- Configure multiple personal API credentials in priority order, with safe fallback before execution on eligible authentication or service failures.
- Track estimated cost and token usage across restarts, by model and session; configure rolling spend and concurrency limits.
- Use adaptive prompt caching and targeted session discovery to reduce avoidable input without lowering reasoning effort.
- French and English interface, local preferences and keyboard shortcuts.

## Requirements

- Windows 10/11, Microsoft Edge or a compatible default browser.
- [Claude Code](https://code.claude.com/docs/en/setup) installed locally and up to date (the installed version must support streaming JSON, permission prompts and budget flags).
- Your own Anthropic Console API key and, where required, workspace ID.
- Python 3.11+ for the local bridge and source builds.

## Run from source

```powershell
python -m pip install -r requirements.txt
foreach ($name in @("relay-logo.ico", "relay-logo.png")) {
    [IO.File]::WriteAllBytes((Join-Path $PWD $name), [Convert]::FromBase64String((Get-Content -Raw "$name.b64")))
}
python build-premium.py
python relay_i18n.py
python studio.py
```

Run `./build.ps1` in PowerShell to produce a standalone Windows launcher in `dist/`. The build script restores the encoded icon assets and generates both interface languages. Claude Code and Python for the MCP bridge remain external dependencies.

## Security and billing

Relay binds its local service to loopback and authenticates local API requests. Optional credential storage uses Windows Credential Manager and a user-bound DPAPI-encrypted backup; credentials are not included in exported source. Each user supplies and is billed for their own Anthropic API usage. Never share keys, use another person's credentials without authorization, or use fallback to evade provider restrictions. Cost figures are local estimates, not an invoice; already running requests may exceed estimated thresholds. Verify actual charges in Anthropic Console. Full Access permits local tool execution, including file changes: enable it only for trusted projects. Relay does not import Claude.ai OAuth credentials or provide cloud-only subscription connectors. Historical subscription costs cannot be reliably recovered as API charges.

## Independence

Relay Studio is an independent open-source project, not affiliated with or endorsed by Anthropic. Claude Code is an external dependency, installed and used as distributed by Anthropic. Use is subject to [Anthropic's applicable terms and policies](https://www.anthropic.com/legal) and [Claude Code authentication requirements](https://code.claude.com/docs/en/legal-and-compliance). No Claude Code binaries are redistributed.

## Licence

MIT — see [LICENSE](LICENSE).
