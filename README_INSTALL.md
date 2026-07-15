# Codex Voice Brief Avatar 2.1.2

A local Codex plugin that turns the final Codex response into a concise Chinese brief, reads it aloud, and shows a lightweight customizable desktop avatar while Codex works.

## Included features

- Animated desktop avatar with built-in vector artwork
- Four built-in themes: Orbit, Mint, Ember, and Mono
- Lifecycle states: idle, thinking, working, testing, success, failed, and waiting
- Subtitle bubble synchronized with the generated brief
- Importable PNG/GIF avatar ZIP packages
- Local Chinese task brief generation without a second model call
- Windows system TTS and desktop notifications
- Markdown and JSON brief archive
- Quiet hours, minimum task duration, duplicate suppression, and configurable result display time
- Graphical settings window
- Upgrade support from Codex Voice Brief 1.x while preserving configuration and saved briefs

## Windows installation

1. Extract the ZIP completely.
2. Double-click `install.cmd`.
3. Restart Codex.
4. Open `/hooks` in Codex and trust the hooks from **Codex Voice Brief Avatar**.
5. Double-click `configure.cmd`.
6. Run `test-avatar.cmd` and `test-voice.cmd`.

The first option in `configure.cmd` is the assistant master switch. Turning it off stops all Hook side effects, pending speech and notifications, and the standalone avatar process while preserving the individual feature settings.

Requirements:

- Windows 10 or Windows 11
- Python 3.9 or newer with Tcl/Tk support
- A current Codex installation with plugin and Hook support

The installer uses a local Codex marketplace and does not upload avatar images, briefs, or configuration.

## Main commands

| File | Purpose |
|---|---|
| `install.cmd` | Install or upgrade the plugin |
| `configure.cmd` | Open the graphical settings window |
| `start-avatar.cmd` | Start or reveal the desktop avatar |
| `test-avatar.cmd` | Cycle through avatar states |
| `test-voice.cmd` | Test avatar, speech, and notification |
| `uninstall.cmd` | Remove the plugin while preserving user data |

To remove all saved configuration, avatar packs, and briefs:

```powershell
powershell -ExecutionPolicy Bypass -File .\uninstall.ps1 -RemoveData
```

## Storage locations

```text
%USERPROFILE%\.codex-voice-brief\
├── config.json
├── avatar-state.json
├── avatars\
├── briefs\YYYY-MM-DD\
├── logs\errors.log
└── marketplace\
```

User avatar packs and brief archives remain outside the plugin installation, so plugin upgrades do not overwrite them.

## Custom avatar packs

Use `configure.cmd` → **Avatar** → **Import ZIP avatar package**.

A package must contain `avatar.json` and at least one `idle` image. Supported image formats are PNG, GIF, PPM, and PGM. Other states fall back to `working` or `idle` when their images are missing.

A ready-to-import example is included at:

```text
examples\sample-avatar-pack.zip
```

See `CUSTOM_AVATAR_GUIDE.md` for the format.

## How states are selected

- `SessionStart`: idle
- `UserPromptSubmit`: thinking
- File reads and searches: thinking
- File edits and general commands: working
- Test, build, compile, or lint commands: testing
- Successful Stop brief: success
- Failed or partially completed Stop brief: failed
- Unclassified completion or a decision request: waiting

The avatar never controls or blocks Codex tools. It only consumes lifecycle event metadata and the final assistant message.

## Troubleshooting

### Nothing happens after installation

Restart Codex, open `/hooks`, and trust the current Hook definitions. Plugin Hooks are not automatically trusted.

### Avatar does not open

Run `test-avatar.cmd`. If the console reports that Tkinter is missing, reinstall Python and enable **Tcl/Tk and IDLE**.

### Voice is silent

Run `test-voice.cmd`, then check Windows sound output and Edge network availability. The default engine is Edge Neural TTS, with Windows SAPI as the offline fallback.

### A previous avatar stays open after upgrade

Run `uninstall.cmd`, then install again. The installer normally stops the previous avatar process automatically.

### Logs

```text
%USERPROFILE%\.codex-voice-brief\logs\errors.log
```

## Optional cloud brief refinement

The default brief remains local and rule-based. To enable grounded cloud refinement, open `configure.cmd` → **Brief Refinement**, then configure an OpenAI-compatible Base URL, model, and API-key environment-variable name.

```powershell
[Environment]::SetEnvironmentVariable(
  "CODEX_VOICE_BRIEF_API_KEY",
  "your API key",
  "User"
)
```

Restart Codex and the avatar after changing the user environment. The API key is not stored in `config.json`. Candidate facts are capped at 2,000 characters, the model may return only `speech` and `fact_ids`, and all failures fall back to the local deterministic brief.

## Privacy

The default configuration is local-only:

- No extra LLM request is made unless cloud brief refinement is explicitly enabled.
- When enabled, only the bounded candidate-fact package is sent to the user-configured endpoint; the API key is sent only as the authorization header.
- No avatar image is uploaded.
- The plugin reads the Hook event payload supplied by Codex.
- The final message is archived only when local archive is enabled.
