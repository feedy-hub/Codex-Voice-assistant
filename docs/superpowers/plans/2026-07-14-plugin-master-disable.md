# Plugin Master Disable Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the plugin-owned master switch stop every Hook side effect, pending delivery, and the standalone avatar process, while preserving all child settings for later re-enable.

**Architecture:** The top-level `enabled` value becomes the authoritative runtime gate at every entry point. Hooks and workers return before side effects, the settings UI writes the flag before starting or stopping the avatar, and the avatar cooperatively exits when either the master or avatar switch becomes false.

**Tech Stack:** Python 3.9+, unittest/mock, Tkinter, PowerShell installer/uninstaller, Codex command Hooks.

---

## File map

- Modify `plugins/codex-voice-brief/scripts/hook.py`: master gate before event dispatch.
- Modify `plugins/codex-voice-brief/scripts/avatar_state.py`: cooperative, PID-safe avatar stop helper.
- Modify `plugins/codex-voice-brief/scripts/avatar_app.py`: exit instead of hiding when disabled.
- Modify `plugins/codex-voice-brief/scripts/configure_gui.py`: explicit master-switch label and save-time lifecycle action.
- Modify `plugins/codex-voice-brief/scripts/worker.py`: drop queued work when disabled.
- Modify `uninstall.ps1`: cooperative exit followed by command-line-verified fallback termination.
- Modify `tests/test_hook_integration.py`: disabled Hook integration coverage.
- Create `tests/test_master_switch.py`: avatar, settings, and worker unit coverage.
- Modify `tests/test_avatar_tick.py`: disabled avatar exits and stops polling.
- Modify `tests/test_package.py`: uninstaller safety and version assertions.
- Modify package metadata/docs/hash manifest for version 2.1.2.

### Task 1: Gate every Hook event

**Files:**
- Modify: `tests/test_hook_integration.py`
- Modify: `plugins/codex-voice-brief/scripts/hook.py:347-373`

- [ ] **Step 1: Write the failing integration test**

Change the test helper to accept a master-switch value:

```python
def run_hook(self, payload, home, *, enabled=True):
    # existing environment setup
    config = json.loads((PLUGIN / "config" / "default.json").read_text(encoding="utf-8"))
    config["enabled"] = enabled
    # keep the existing speech, notification, avatar, and duration test overrides
```

Add:

```python
def test_disabled_master_switch_skips_all_hook_side_effects(self):
    with tempfile.TemporaryDirectory() as temp:
        home = Path(temp)
        base = {"session_id": "off", "turn_id": "off", "cwd": str(home)}
        payloads = [
            {**base, "hook_event_name": "SessionStart"},
            {**base, "hook_event_name": "UserPromptSubmit", "prompt": "build it"},
            {**base, "hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "pytest"}},
            {**base, "hook_event_name": "PostToolUse", "tool_name": "Bash", "tool_response": {"output": "ok"}},
            {
                **base,
                "hook_event_name": "Stop",
                "stop_hook_active": False,
                "last_assistant_message": "The task completed and all verification passed.",
            },
        ]
        for payload in payloads:
            result = self.run_hook(payload, home, enabled=False)
            self.assertIsInstance(result, dict)

        self.assertFalse((home / "avatar-state.json").exists())
        self.assertFalse(list((home / "briefs").rglob("*")))
        self.assertFalse(list((home / "queue").glob("job-*.json")))
        self.assertFalse(list((home / "plugin-data" / "state").glob("turn-*.json")))
```

- [ ] **Step 2: Run the targeted test and verify RED**

Run:

```powershell
py -3 -m unittest discover -s tests -p test_hook_integration.py -v
```

Expected: `test_disabled_master_switch_skips_all_hook_side_effects` fails because UserPromptSubmit or tool Hooks still write state.

- [ ] **Step 3: Add the minimal master gate**

In `hook.main()`, immediately after `config = load_config()`, add:

```python
if not config.get("enabled", True):
    output_for_event(event)
    return 0
```

Do not duplicate enabled checks inside individual handlers; the single entry gate is authoritative.

- [ ] **Step 4: Run the targeted test and verify GREEN**

Run the same unittest command. Expected: all Hook integration tests pass.

### Task 2: Make avatar shutdown cooperative and terminal

**Files:**
- Create: `tests/test_master_switch.py`
- Modify: `tests/test_avatar_tick.py`
- Modify: `plugins/codex-voice-brief/scripts/avatar_state.py:52-169`
- Modify: `plugins/codex-voice-brief/scripts/avatar_app.py:150-431`

- [ ] **Step 1: Write failing avatar lifecycle tests**

Create `tests/test_master_switch.py` with shared imports and:

```python
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PACKAGE = Path(__file__).resolve().parents[1]
PLUGIN = PACKAGE / "plugins" / "codex-voice-brief"
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))

import avatar_state


class MasterSwitchTests(unittest.TestCase):
    def test_stop_avatar_requests_exit_and_cleans_runtime_files(self):
        with tempfile.TemporaryDirectory() as temp:
            old_home = os.environ.get("CODEX_VOICE_BRIEF_HOME")
            os.environ["CODEX_VOICE_BRIEF_HOME"] = temp
            try:
                avatar_state.avatar_pid_path().write_text("42", encoding="utf-8")
                avatar_state.avatar_launch_lock_path().write_text("42", encoding="utf-8")
                with mock.patch.object(avatar_state, "process_alive", side_effect=[True, False]), mock.patch.object(
                    avatar_state, "request_avatar_exit"
                ) as request_exit:
                    self.assertTrue(avatar_state.stop_avatar(timeout_seconds=0.1, poll_interval=0))
                request_exit.assert_called_once_with()
                self.assertFalse(avatar_state.avatar_pid_path().exists())
                self.assertFalse(avatar_state.avatar_launch_lock_path().exists())
            finally:
                if old_home is None:
                    os.environ.pop("CODEX_VOICE_BRIEF_HOME", None)
                else:
                    os.environ["CODEX_VOICE_BRIEF_HOME"] = old_home

    def test_stop_avatar_cleans_stale_pid_without_signalling(self):
        with mock.patch.object(avatar_state, "_read_pid", return_value=99), mock.patch.object(
            avatar_state, "process_alive", return_value=False
        ), mock.patch.object(avatar_state, "request_avatar_exit") as request_exit, mock.patch.object(
            avatar_state, "_clear_avatar_runtime_files"
        ) as clear_files:
            self.assertTrue(avatar_state.stop_avatar())
        request_exit.assert_not_called()
        clear_files.assert_called_once_with()
```

Extend `tests/test_avatar_tick.py`:

```python
from unittest import mock

def test_disabled_master_switch_closes_avatar_and_stops_polling(self):
    app = object.__new__(AvatarApp)
    app.root = FakeRoot()
    app.config = {"enabled": False}
    app.avatar_config = {"enabled": True}
    app._closing = False
    app._reload_config_if_needed = lambda: None
    app._reload_state_if_needed = lambda: None
    app.close = mock.Mock(side_effect=lambda: setattr(app, "_closing", True))

    app._tick()

    app.close.assert_called_once_with()
    self.assertEqual(app.root.after_calls, [])
```

- [ ] **Step 2: Run the lifecycle tests and verify RED**

Run:

```powershell
py -3 -m unittest discover -s tests -p test_master_switch.py -v
py -3 -m unittest discover -s tests -p test_avatar_tick.py -v
```

Expected: missing `stop_avatar`, and the disabled avatar currently withdraws and schedules another poll.

- [ ] **Step 3: Implement cooperative stop**

In `avatar_state.py`, add:

```python
def _clear_avatar_runtime_files() -> None:
    for path in (avatar_pid_path(), avatar_launch_lock_path()):
        try:
            path.unlink(missing_ok=True)
        except Exception:
            pass


def stop_avatar(timeout_seconds: float = 1.5, poll_interval: float = 0.05) -> bool:
    pid = _read_pid()
    if not process_alive(pid):
        _clear_avatar_runtime_files()
        return True

    request_avatar_exit()
    deadline = time.monotonic() + max(0.0, timeout_seconds)
    while time.monotonic() < deadline:
        if not process_alive(pid):
            _clear_avatar_runtime_files()
            return True
        time.sleep(max(0.0, poll_interval))

    log_error("avatar-stop", RuntimeError(f"avatar process {pid} did not exit before timeout"))
    return False
```

This never force-kills an arbitrary PID. The exit request is consumed only by the avatar state loop.

- [ ] **Step 4: Make disabled state exit the avatar**

In `AvatarApp.__init__`, initialize `self._closing = False`.

Change the disabled branch in `_tick()`:

```python
if not self.config.get("enabled", True) or not self.avatar_config.get("enabled", True):
    self.close()
    return
```

Change the `finally` reschedule:

```python
if not getattr(self, "_closing", False):
    try:
        self.root.after(next_delay, self._tick)
    except tk.TclError:
        pass
```

Make `close()` idempotent:

```python
def close(self) -> None:
    if getattr(self, "_closing", False):
        return
    self._closing = True
    # retain existing PID ownership check and root.destroy()
```

- [ ] **Step 5: Run lifecycle tests and verify GREEN**

Run both targeted unittest commands. Expected: all pass.

### Task 3: Wire the settings master switch to lifecycle actions

**Files:**
- Modify: `tests/test_master_switch.py`
- Modify: `plugins/codex-voice-brief/scripts/configure_gui.py:10-15, 232-248, 395-406`

- [ ] **Step 1: Write failing settings tests**

Append to `MasterSwitchTests`:

```python
def test_settings_save_disabled_stops_without_restarting_avatar(self):
    import configure_gui

    with tempfile.TemporaryDirectory() as temp:
        old_home = os.environ.get("CODEX_VOICE_BRIEF_HOME")
        os.environ["CODEX_VOICE_BRIEF_HOME"] = temp
        try:
            app = configure_gui.SettingsApp()
            app.root.withdraw()
            app.vars["enabled"].set(False)
            with mock.patch.object(configure_gui, "stop_avatar") as stop, mock.patch.object(
                configure_gui, "ensure_avatar_running"
            ) as start, mock.patch.object(configure_gui.messagebox, "showinfo"):
                app.save()
            stop.assert_called_once_with()
            start.assert_not_called()
            saved = json.loads((Path(temp) / "config.json").read_text(encoding="utf-8"))
            self.assertFalse(saved["enabled"])
            app.root.destroy()
        finally:
            if old_home is None:
                os.environ.pop("CODEX_VOICE_BRIEF_HOME", None)
            else:
                os.environ["CODEX_VOICE_BRIEF_HOME"] = old_home

def test_settings_save_enabled_starts_avatar(self):
    import configure_gui

    with tempfile.TemporaryDirectory() as temp:
        old_home = os.environ.get("CODEX_VOICE_BRIEF_HOME")
        os.environ["CODEX_VOICE_BRIEF_HOME"] = temp
        try:
            app = configure_gui.SettingsApp()
            app.root.withdraw()
            app.vars["enabled"].set(True)
            with mock.patch.object(configure_gui, "stop_avatar") as stop, mock.patch.object(
                configure_gui, "ensure_avatar_running"
            ) as start, mock.patch.object(configure_gui, "write_avatar_state"), mock.patch.object(
                configure_gui.messagebox, "showinfo"
            ):
                app.save()
            start.assert_called_once_with(app.config)
            stop.assert_not_called()
            app.root.destroy()
        finally:
            if old_home is None:
                os.environ.pop("CODEX_VOICE_BRIEF_HOME", None)
            else:
                os.environ["CODEX_VOICE_BRIEF_HOME"] = old_home
```

- [ ] **Step 2: Run settings tests and verify RED**

Run:

```powershell
py -3 -m unittest discover -s tests -p test_master_switch.py -v
```

Expected: import or assertion failure because `configure_gui` does not use `stop_avatar`.

- [ ] **Step 3: Implement save-time start/stop**

Import:

```python
from avatar_state import ensure_avatar_running, stop_avatar, write_avatar_state
```

Rename the existing behavior-tab checkbox to `启用 Codex Voice Brief 助手（总开关）`.

Replace the unconditional lifecycle calls in `save()`:

```python
self._collect()
atomic_write_json(config_path(), self.config)
if self.config.get("enabled", True):
    ensure_avatar_running(self.config)
    write_avatar_state(
        "idle",
        title="设置已应用",
        text="新的助手设置已经生效。",
        duration_seconds=8,
    )
else:
    stop_avatar()
messagebox.showinfo("Codex Voice Brief Avatar", "设置已保存并应用。")
```

- [ ] **Step 4: Run settings tests and verify GREEN**

Run the targeted test file. Expected: all pass.

### Task 4: Drop queued delivery and make uninstall safe

**Files:**
- Modify: `tests/test_master_switch.py`
- Modify: `tests/test_package.py`
- Modify: `plugins/codex-voice-brief/scripts/worker.py:17-44`
- Modify: `uninstall.ps1:15-28`

- [ ] **Step 1: Write failing worker and package tests**

Append:

```python
def test_worker_drops_job_when_master_switch_is_disabled(self):
    import worker

    with tempfile.TemporaryDirectory() as temp:
        job_path = Path(temp) / "job.json"
        job_path.write_text(json.dumps({"notify": True, "speak": True}), encoding="utf-8")
        with mock.patch.object(sys, "argv", ["worker.py", str(job_path)]), mock.patch.object(
            worker, "load_config", return_value={"enabled": False}
        ), mock.patch.object(worker, "notify") as notify, mock.patch.object(worker, "speak") as speak:
            self.assertEqual(worker.main(), 0)
        notify.assert_not_called()
        speak.assert_not_called()
        self.assertFalse(job_path.exists())
```

Add to `tests/test_package.py`:

```python
def test_uninstaller_only_force_stops_verified_avatar_process(self):
    script = (PACKAGE / "uninstall.ps1").read_text(encoding="utf-8")
    self.assertIn('"__exit__"', script)
    self.assertIn("Get-CimInstance Win32_Process", script)
    self.assertIn("avatar_app.py", script)
```

- [ ] **Step 2: Run tests and verify RED**

Run:

```powershell
py -3 -m unittest discover -s tests -p test_master_switch.py -v
py -3 -m unittest discover -s tests -p test_package.py -v
```

Expected: worker calls delivery functions; uninstaller lacks cooperative/verified stop markers.

- [ ] **Step 3: Gate the worker**

Immediately after `config = load_config()`:

```python
if not config.get("enabled", True):
    return 0
```

Keep this inside the existing `try/finally` so the job file is always deleted.

- [ ] **Step 4: Add cooperative and verified uninstall stop**

Before force termination, write an `__exit__` state, wait up to two seconds for the PID to disappear, then inspect the remaining process:

```powershell
$AvatarState = Join-Path $HomeRoot "avatar-state.json"
@{
    status = "__exit__"
    title = "Codex 助手"
    text = ""
    updated_at = [DateTimeOffset]::Now.ToUnixTimeMilliseconds() / 1000
} | ConvertTo-Json | Set-Content -LiteralPath $AvatarState -Encoding UTF8

$Deadline = (Get-Date).AddSeconds(2)
while ((Get-Date) -lt $Deadline -and (Get-Process -Id $AvatarPid -ErrorAction SilentlyContinue)) {
    Start-Sleep -Milliseconds 100
}
$AvatarProcess = Get-CimInstance Win32_Process -Filter "ProcessId = $AvatarPid" -ErrorAction SilentlyContinue
if ($AvatarProcess -and $AvatarProcess.CommandLine -like "*codex-voice-brief*avatar_app.py*") {
    Stop-Process -Id $AvatarPid -Force -ErrorAction SilentlyContinue
}
```

Then remove the PID file as before.

- [ ] **Step 5: Run tests and verify GREEN**

Run both targeted test commands. Expected: all pass.

### Task 5: Package, install, and end-to-end verification

**Files:**
- Modify: `plugins/codex-voice-brief/.codex-plugin/plugin.json`
- Modify: `PACKAGE_INFO.json`
- Modify: `install.ps1`
- Modify: `START_HERE.txt`
- Modify: `README_INSTALL.md`
- Modify: `README.md`
- Modify: `README_EN.md`
- Modify: `tests/test_package.py`
- Modify: `PACKAGE_FILE_HASHES.txt`

- [ ] **Step 1: Bump the package version to 2.1.2**

Replace current package/version assertions from `2.1.1` with `2.1.2` in all listed metadata and documentation files. Add a short README note:

```markdown
The plugin settings page includes a master switch. Turning it off stops all Hook side effects, pending speech/notifications, and the standalone avatar without deleting child settings.
```

Provide the equivalent Chinese text in `README.md`.

- [ ] **Step 2: Regenerate and verify package hashes**

Use the existing 75 paths in `PACKAGE_FILE_HASHES.txt`, recompute SHA-256 for each listed file, and write lowercase hashes without changing path order. Then independently verify every line against `Get-FileHash -Algorithm SHA256`.

- [ ] **Step 3: Run the complete test suite**

Run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run-tests.ps1
```

Expected: compile succeeds, all unittest cases pass, avatar self-test returns `{"ok": true, ...}`, exit code 0.

- [ ] **Step 4: Install the verified package**

Run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

Expected: installed plugin version 2.1.2, existing user configuration preserved.

- [ ] **Step 5: Verify master-off behavior against the installed copy**

Back up `~/.codex-voice-brief/config.json`, atomically set only top-level `enabled=false`, and wait up to three seconds.

Verify:

```powershell
Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -like '*codex-voice-brief*avatar_app.py*' }
```

Expected: no avatar process.

Run a disabled Hook with a temporary home and confirm no avatar state, brief, queue job, or turn-state file is created.

- [ ] **Step 6: Verify re-enable behavior**

Restore the saved child settings, set only top-level `enabled=true`, invoke `start-avatar.ps1`, and verify the running command line references the installed `2.1.2\scripts\avatar_app.py`.

If Codex reports Hook commands as untrusted after reinstall, open `/hooks`, review the plugin-bundled commands, and trust them before final live testing.

- [ ] **Step 7: Commit the implementation intentionally**

Review `git diff --check`, the full diff, and `git status --short`. Stage only the master-switch implementation, its tests/docs, and the already-associated 2.1.1-to-2.1.2 package updates; do not include unrelated workspace changes.

```powershell
git commit -m "Fix plugin master disable lifecycle"
```
