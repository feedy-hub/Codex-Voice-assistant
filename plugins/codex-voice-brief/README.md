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
        ↓                         candidate facts + detached worker
avatar_app.py
                                                ↓
                          optional cloud refinement + local validation
                                                ↓
                                      archive + notification + TTS
```

The Hook process exits quickly. Desktop rendering and speech run in detached local processes and do not block the Codex turn.

Cloud speech refinement is opt-in. Candidate facts are capped at 2,000 characters, validated model output contains only `speech` and `fact_ids`, and any missing configuration or invalid response falls back to deterministic local speech.

Configuration and user assets are stored under `~/.codex-voice-brief` rather than inside the plugin directory.
