# Avatar Menu Permanent Exit Design

## Context

The Codex plugin UI exposes a toggle for the `Voice Brief Control` skill. Disabling that skill does not disable the plugin Hooks or the standalone avatar process. Separately, the avatar context-menu command named `退出桌面角色` currently calls the same temporary `close()` method used for programmatic shutdown. A later Hook can therefore relaunch the avatar while the assistant configuration remains enabled.

## Selected Behavior

Replace the context-menu command with an explicit permanent action named `关闭助手并退出`. When selected, it must:

1. Load the current user configuration.
2. Set only the top-level `enabled` field to `false`.
3. Persist the configuration atomically.
4. Close the current avatar process and clean up its PID file through the existing `close()` lifecycle.

The existing `close()` method remains a temporary, process-only shutdown path. Internal shutdown, installer upgrades, tests, and master-switch polling must not rewrite the user's configuration.

## Alternatives Considered

### Change `close()` globally

This is smaller but unsafe. Every programmatic shutdown would disable the assistant, including upgrades and internal lifecycle handling.

### Keep temporary exit and only clarify the label

This avoids configuration writes but does not meet the user's expectation that the assistant stays closed after the menu action.

### Dedicated permanent-exit command (selected)

This gives the explicit user action permanent semantics while preserving safe internal shutdown behavior.

## Components and Data Flow

- `avatar_app.py` adds a dedicated method for the context-menu action.
- The method loads configuration through the existing runtime helper, changes only `enabled`, and writes it with the existing atomic JSON writer.
- After the write succeeds, it calls `close()`.
- The menu binds `关闭助手并退出` to the new method instead of binding directly to `close()`.
- Existing Hook and worker master gates observe `enabled=false`, so later events produce no avatar, speech, notification, queue, or archive side effects.

## Error Handling

If the configuration write fails, the method logs the error and keeps the avatar open. This avoids presenting a successful permanent exit when the assistant would immediately relaunch. No child settings are changed.

## Tests

- A regression test verifies that the permanent menu action writes `enabled=false` and then closes the avatar.
- A regression test verifies that plain `close()` does not change configuration.
- Existing master-switch, avatar lifecycle, Hook, worker, package, and full-suite tests must remain green.

## Success Criteria

- Selecting `关闭助手并退出` leaves no avatar process running.
- The user configuration contains top-level `enabled=false` while all child settings are preserved.
- Subsequent Hooks do not relaunch the avatar.
- Re-enabling from the settings window restores normal behavior.
