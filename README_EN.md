<div align="center">
  <img src="assets/readme-banner.png" alt="Codex Voice Assistant" width="100%">

  <p>
    <a href="https://github.com/feedy-hub/Codex-Voice-assistant/releases"><img alt="Version" src="https://img.shields.io/badge/version-2.1.2-6757E6"></a>
    <img alt="Platform" src="https://img.shields.io/badge/platform-Windows%2010%20%7C%2011-0078D4">
    <img alt="Python" src="https://img.shields.io/badge/python-3.9%2B-3776AB">
    <a href="plugins/codex-voice-brief/LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-2ea44f"></a>
    <img alt="Tests" src="https://img.shields.io/badge/tests-75%20passed-22c55e">
    <img alt="Privacy" src="https://img.shields.io/badge/default-local--first-0ea5e9">
    <img alt="Project type" src="https://img.shields.io/badge/project-community-8B5CF6">
  </p>

  <p>
    <a href="#quick-start">Quick Start</a>
    · <a href="#core-capabilities">Features</a>
    · <a href="#installation">Install</a>
    · <a href="#custom-avatar-packs">Custom Avatars</a>
    · <a href="#troubleshooting">Troubleshooting</a>
    · <a href="README.md">中文说明</a>
  </p>
</div>

---

# Codex Voice Assistant

A Windows community plugin for Codex that shows a lightweight desktop assistant while Codex works, then creates a local Chinese task brief, speaks the result, sends a notification, and archives the outcome.

> [!NOTE]
> This is a community project and is not affiliated with or endorsed by OpenAI. Briefs are local and rule-based by default; you may optionally use a custom OpenAI-compatible API for fact-grounded speech refinement. The project does not include native speech input, voice cloning, or automatic Codex submission.

## Quick Start

After installation, use these six steps to get started:

1. Clone the repository or download and fully extract the ZIP.
2. Double-click `install.cmd` to install or upgrade the plugin.
3. Restart Codex.
4. Open `/hooks` in Codex, review, and trust the **Codex Voice Brief Avatar** Hook.
5. Double-click `configure.cmd` to choose an avatar, voice, and screen position.
6. Run `test-avatar.cmd` and `test-voice.cmd` to verify the avatar and speech.

Install from Git:

```powershell
git clone https://github.com/feedy-hub/Codex-Voice-assistant.git
cd Codex-Voice-assistant
.\install.cmd
```

Hook definitions must be reviewed and trusted after installation or any Hook-definition change. Until they are trusted, the assistant cannot receive Codex lifecycle events.

The first setting is the assistant master switch. Turning it off stops all Hook side effects, pending speech and notifications, and the standalone avatar process while preserving the individual voice, notification, and avatar settings for later use.

## Core Capabilities

| Capability | What it does |
| --- | --- |
| Desktop avatar | Shows idle, thinking, working, testing, completed, failed, and waiting states. |
| Local brief | Extracts completion status, tests, risks, and next actions from the final Codex response. |
| Optional smart refinement | Sends at most 2,000 characters of candidate facts to a user-configured small cloud model, then validates cited fact IDs and important numbers locally. |
| Spoken result | Uses an Edge Neural Chinese voice by default and falls back to Windows SAPI when unavailable. |
| Status bubble | Shows task progress and results without blocking Codex. |
| System notifications | Sends a Windows notification when a task completes. |
| Custom avatars | Imports PNG/GIF avatar packs and maps images to lifecycle states. |
| Local archive | Saves task briefs as Markdown and JSON for later review. |

## How It Works

```text
Codex lifecycle events
SessionStart / UserPromptSubmit / PreToolUse / PostToolUse / Stop
                              ↓
                          local Hook
                    ┌─────────┴─────────┐
                    ↓                   ↓
              desktop state file   local structured brief
                    ↓                   ↓
             desktop avatar process  candidate facts + background worker
                                        ↓
                              optional cloud edit → local validation
                                        ↓
                                  archive + notification + TTS
```

The Hook returns quickly. Avatar rendering, notifications, and speech run in separate local processes and do not occupy the Codex turn.

## Installation

### Requirements

- Windows 10 or Windows 11
- Python 3.9 or newer with Tcl/Tk installed
- Codex desktop with plugin and Hook support

### Entry Points

| File | Purpose |
| --- | --- |
| `install.cmd` | Installs or upgrades the plugin. |
| `configure.cmd` | Opens the graphical settings window. |
| `start-avatar.cmd` | Starts or reveals the desktop assistant. |
| `test-avatar.cmd` | Cycles through avatar-state previews. |
| `test-voice.cmd` | Tests the avatar, speech, and notification. |
| `uninstall.cmd` | Removes the plugin while preserving user data. |

See [README_INSTALL.md](README_INSTALL.md) for detailed installation notes. To remove all saved configuration, avatar packs, and briefs:

```powershell
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1 -RemoveData
```

## Common Actions

| What you want to do | How |
| --- | --- |
| Change position, scale, opacity, or voice | Run `configure.cmd`. |
| Disable the assistant completely | Turn off the assistant master switch in settings and save. |
| Disable the assistant and exit | Right-click the avatar and select “Disable the assistant and exit”; re-enable it from `configure.cmd`. |
| Open settings and brief storage | Select “Open data directory” in the settings window. |
| Inspect the latest error | Open `%USERPROFILE%\.codex-voice-brief\logs\errors.log`. |
| Pause spoken output | Disable speech or choose the disabled engine in settings. |
| Change the character | Import an avatar ZIP in settings and select “Save and apply”. |

## States and Desktop Avatar

| State | Trigger |
| --- | --- |
| `idle` | A Codex session starts or waits for work. |
| `thinking` | A user task arrives, files are read, or the project is analyzed. |
| `working` | Files are edited, general development commands run, or project tools are used. |
| `testing` | Tests, builds, compilation, or linting run. |
| `success` | The final response is classified as successfully completed. |
| `failed` | The final response is classified as failed, or the task is only partially complete. |
| `waiting` | The result cannot be classified reliably or a user decision is needed. |

The bubble prioritizes the current Hook state and shows the locally generated task brief after completion. The assistant only consumes Codex-supplied Hook metadata and the final response; it does not control or block Codex tools.

## Custom Avatar Packs

In the settings window, choose **Avatar → Import ZIP avatar package**. A package must contain:

- `avatar.json`
- At least one `idle` image

PNG, GIF, PPM, and PGM are supported. Missing state images fall back to `working` or `idle`. A ready-to-import example is included at [examples/sample-avatar-pack.zip](examples/sample-avatar-pack.zip). See [CUSTOM_AVATAR_GUIDE.md](CUSTOM_AVATAR_GUIDE.md) for the full format.

## Configuration and Data

All user data lives outside the plugin directory, so upgrades do not overwrite personal settings or avatar packs:

```text
%USERPROFILE%\.codex-voice-brief\
├── config.json
├── avatar-state.json
├── avatars\
├── briefs\YYYY-MM-DD\
├── logs\errors.log
└── marketplace\
```

Briefs are archived as Markdown and JSON by default. You can disable archiving or raw-final-message storage in settings.

### Optional Cloud Speech Refinement

Open the **Brief Refinement** settings tab and enter an OpenAI-compatible API Base URL, model name, and API-key environment-variable name. The API key itself is never written to `config.json`.

```powershell
[Environment]::SetEnvironmentVariable(
  "CODEX_VOICE_BRIEF_API_KEY",
  "your API key",
  "User"
)
```

Restart Codex and the desktop assistant afterward. Each candidate-fact package has a hard 2,000-character limit, and the model may return only final `speech` and cited `fact_ids`. Local validation still checks fact IDs, numbers, failure status, and unsafe content. Missing configuration, offline operation, timeout, or invalid output immediately falls back to deterministic local speech. An uncached eligible task typically uses about 600–1,200 tokens.

## Privacy and Network Behavior

- Brief generation is local and rule-based by default; it makes no extra LLM call.
- Candidate facts are sent to the user-configured API only when refinement is explicitly enabled. Full conversation history, API keys, avatar images, and local paths are not included in that request.
- Avatar images, user configuration, and archived briefs are not uploaded by this plugin.
- The Hook processes only lifecycle events and final responses supplied by Codex.
- Edge Neural TTS may require network access; Windows SAPI is the offline fallback when Edge is unavailable.
- Never commit API keys, private briefs, or user data to this repository.

## Troubleshooting

### Nothing happens after installation

Restart Codex, open `/hooks`, and confirm that the current **Codex Voice Brief Avatar** Hook has been reviewed and trusted.

### The avatar does not appear

Run `test-avatar.cmd`. If Tkinter is missing, reinstall Python and enable **Tcl/Tk and IDLE**.

### Speech is silent

Run `test-voice.cmd`, check the Windows output device and Edge network availability, then switch to Windows SAPI in settings if necessary.

### A previous avatar remains after an upgrade

Run `uninstall.cmd`, then install again. The installer normally stops the old process automatically.

### Logs

```text
%USERPROFILE%\.codex-voice-brief\logs\errors.log
```

## Repository Structure and Tests

```text
.
├── plugins/codex-voice-brief/  # manifest, Hooks, scripts, and defaults
├── examples/                   # avatar-package template and sample ZIP
├── tests/                      # 75 automated tests
├── assets/                     # public assets such as the README banner
├── install.ps1                 # installation logic
└── configure.ps1               # settings entry point
```

Run the tests:

```powershell
python -m unittest discover -s tests -q
```

The current 75 automated tests cover brief extraction, fact-package limits, cloud-response validation, caching and fallback, Hook lifecycle behavior, avatar states, custom avatar packs, TTS fallback, Windows hotkeys, and package integrity.

## Contributing and License

Issues and pull requests are welcome. Before submitting, keep the Windows installation path working, run the full test suite, and do not include `__pycache__`, logs, user configuration, API keys, or private briefs.

This project is released under the [MIT License](plugins/codex-voice-brief/LICENSE).
