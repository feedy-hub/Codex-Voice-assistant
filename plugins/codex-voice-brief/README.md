# Codex Voice Brief Avatar

Codex lifecycle Hooks drive a local desktop avatar, concise Chinese completion briefs, system speech, notifications, and Markdown/JSON archives.

## Runtime design

```text
SessionStart / UserPromptSubmit / PreToolUse / PostToolUse / Stop
                            ↓
                         hook.py
        ┌───────────────────┴───────────────────┐
        ↓                                       ↓
avatar-state.json                         structured brief
        ↓                               archive + TTS worker
avatar_app.py
```

The Hook process exits quickly. Desktop rendering and speech run in detached local processes and do not block the Codex turn.

Configuration and user assets are stored under `~/.codex-voice-brief` rather than inside the plugin directory.
