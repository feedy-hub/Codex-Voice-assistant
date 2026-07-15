# Avatar Menu Permanent Exit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the avatar's explicit right-click exit action persist the assistant master switch as disabled so later Hooks cannot relaunch it.

**Architecture:** Add one dedicated user-intent method to `AvatarApp` that atomically changes only the top-level `enabled` setting and then delegates process teardown to the existing temporary `close()` method. Bind only the context-menu command to this method; all programmatic close paths remain configuration-neutral.

**Tech Stack:** Python 3.9+, Tkinter, `unittest`, `unittest.mock`, PowerShell packaging and installation scripts.

---

## File Map

- Modify `plugins/codex-voice-brief/scripts/avatar_app.py`: implement the permanent-exit command and bind it to the context menu.
- Create `tests/test_avatar_menu_exit.py`: isolate the permanent-exit behavior, write-failure behavior, temporary-close behavior, and menu binding.
- Modify `README.md`: document the permanent right-click exit behavior in Chinese.
- Modify `README_EN.md`: document the same behavior in English.
- Modify `PACKAGE_FILE_HASHES.txt`: refresh checksums for changed packaged files.

### Task 1: Permanent Avatar Exit Behavior

**Files:**
- Create: `tests/test_avatar_menu_exit.py`
- Modify: `plugins/codex-voice-brief/scripts/avatar_app.py:1-25,310-320,635-647`

- [ ] **Step 1: Write the failing permanent-exit tests**

Create `tests/test_avatar_menu_exit.py` with tests using `object.__new__(AvatarApp)` and `unittest.mock.patch`:

```python
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import avatar_app
from avatar_app import AvatarApp


class AvatarMenuExitTests(unittest.TestCase):
    def test_permanent_exit_method_exists(self):
        self.assertTrue(hasattr(AvatarApp, "disable_and_close"))

    def test_permanent_exit_disables_master_switch_and_preserves_children(self):
        app = object.__new__(AvatarApp)
        app.close = mock.Mock()
        config = {"enabled": True, "speech": {"enabled": True}, "avatar": {"theme": "orbit"}}
        target = Path("config.json")

        with mock.patch.object(avatar_app, "load_config", return_value=config), mock.patch.object(
            avatar_app, "config_path", return_value=target
        ), mock.patch.object(avatar_app, "atomic_write_json") as write:
            app.disable_and_close()

        self.assertFalse(config["enabled"])
        self.assertEqual(config["speech"], {"enabled": True})
        self.assertEqual(config["avatar"], {"theme": "orbit"})
        write.assert_called_once_with(target, config)
        app.close.assert_called_once_with()

    def test_permanent_exit_keeps_avatar_open_when_config_write_fails(self):
        app = object.__new__(AvatarApp)
        app.close = mock.Mock()
        failure = OSError("write failed")

        with mock.patch.object(avatar_app, "load_config", return_value={"enabled": True}), mock.patch.object(
            avatar_app, "atomic_write_json", side_effect=failure
        ), mock.patch.object(avatar_app, "log_error") as log_error:
            app.disable_and_close()

        log_error.assert_called_once_with("avatar-permanent-exit", failure)
        app.close.assert_not_called()

    def test_temporary_close_does_not_write_configuration(self):
        app = object.__new__(AvatarApp)
        app._closing = False
        app.root = mock.Mock()

        with mock.patch.object(avatar_app, "avatar_pid_path", return_value=Path("missing-avatar.pid")), mock.patch.object(
            avatar_app, "atomic_write_json"
        ) as write:
            app.close()

        write.assert_not_called()
        app.root.destroy.assert_called_once_with()

    def test_context_menu_uses_explicit_permanent_exit_action(self):
        app = object.__new__(AvatarApp)
        app.root = object()
        app.disable_and_close = mock.Mock()
        menu = mock.Mock()
        event = SimpleNamespace(x_root=10, y_root=20)

        with mock.patch.object(avatar_app.tk, "Menu", return_value=menu):
            app._show_menu(event)

        menu.add_command.assert_any_call(label="关闭助手并退出", command=app.disable_and_close)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the test and verify RED**

Run:

```powershell
python -m unittest tests.test_avatar_menu_exit.AvatarMenuExitTests.test_permanent_exit_method_exists -v
```

Expected: FAIL with an assertion that `AvatarApp.disable_and_close` does not exist. This establishes the RED state without failing on test setup.

- [ ] **Step 3: Implement the minimal permanent-exit method**

In `avatar_app.py`, extend the runtime import:

```python
from runtime import atomic_write_json, avatar_launch_lock_path, avatar_pid_path, config_path, load_config, log_error, plugin_root, user_home
```

Add the dedicated method without changing `close()`:

```python
    def disable_and_close(self) -> None:
        try:
            config = load_config()
            config["enabled"] = False
            atomic_write_json(config_path(), config)
        except Exception as exc:
            log_error("avatar-permanent-exit", exc)
            return
        self.close()
```

Change the menu binding:

```python
        menu.add_command(label="关闭助手并退出", command=self.disable_and_close)
```

- [ ] **Step 4: Run the focused tests and verify GREEN**

Run:

```powershell
python -m unittest tests.test_avatar_menu_exit tests.test_avatar_tick tests.test_master_switch -v
```

Expected: all focused tests PASS.

- [ ] **Step 5: Commit the behavior**

```powershell
git add tests/test_avatar_menu_exit.py plugins/codex-voice-brief/scripts/avatar_app.py
git commit -m "Make avatar menu exit disable the assistant"
```

### Task 2: Documentation and Package Integrity

**Files:**
- Modify: `README.md`
- Modify: `README_EN.md`
- Modify: `PACKAGE_FILE_HASHES.txt`

- [ ] **Step 1: Add a failing documentation assertion**

Extend `tests/test_package.py::test_readmes_document_master_switch`:

```python
        self.assertIn("关闭助手并退出", (PACKAGE / "README.md").read_text(encoding="utf-8"))
        self.assertIn("disable the assistant and exit", (PACKAGE / "README_EN.md").read_text(encoding="utf-8").lower())
```

- [ ] **Step 2: Run the package test and verify RED**

Run:

```powershell
python -m unittest tests.test_package.PackageTests.test_readmes_document_master_switch -v
```

Expected: FAIL because the new menu action is not documented.

- [ ] **Step 3: Document the behavior**

Add to the Chinese common-actions table:

```markdown
| 永久关闭助手 | 右键桌面角色并选择“关闭助手并退出”；重新启用时运行 `configure.cmd`，打开总开关并保存。 |
```

Add the English equivalent:

```markdown
| Disable the assistant and exit | Right-click the avatar and select “Disable the assistant and exit”; re-enable it from `configure.cmd`. |
```

Update both README test badges from `71 passed` to `75 passed`.

- [ ] **Step 4: Refresh and independently verify package hashes**

Add `tests/test_avatar_menu_exit.py` next to the other avatar tests in `PACKAGE_FILE_HASHES.txt`. Recompute every entry using `Get-FileHash -Algorithm SHA256`, preserving relative paths and order:

```powershell
$manifest = Join-Path (Get-Location) 'PACKAGE_FILE_HASHES.txt'
$paths = @(Get-Content -LiteralPath $manifest -Encoding UTF8 | ForEach-Object {
    if ($_ -notmatch '^[0-9a-fA-F]{64}  (.+)$') { throw "Invalid manifest line: $_" }
    $Matches[1]
})
$newPath = 'tests/test_avatar_menu_exit.py'
if ($newPath -notin $paths) {
    $anchor = [Array]::IndexOf($paths, 'tests/test_avatar_layout.py')
    if ($anchor -lt 0) { throw 'Avatar test anchor not found' }
    $paths = @($paths[0..$anchor]) + $newPath + @($paths[($anchor + 1)..($paths.Count - 1)])
}
$entries = foreach ($relative in $paths) {
    $path = Join-Path (Get-Location) $relative
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Missing file: $relative" }
    "$((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant())  $relative"
}
[IO.File]::WriteAllLines($manifest, [string[]]$entries, [Text.UTF8Encoding]::new($false))

$verified = 0
foreach ($line in Get-Content -LiteralPath $manifest -Encoding UTF8) {
    if ($line -notmatch '^([0-9a-f]{64})  (.+)$') { throw "Invalid regenerated line: $line" }
    $actual = (Get-FileHash -LiteralPath (Join-Path (Get-Location) $Matches[2]) -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $Matches[1]) { throw "Hash mismatch: $($Matches[2])" }
    $verified++
}
if ($verified -ne 76) { throw "Expected 76 entries, got $verified" }
"Verified package hashes: $verified"
```

Expected: `Verified package hashes: 76` and zero mismatches.

- [ ] **Step 5: Run package tests and commit**

Run:

```powershell
python -m unittest discover -s tests -p test_package.py -v
```

Expected: all package tests PASS.

Commit:

```powershell
git add README.md README_EN.md PACKAGE_FILE_HASHES.txt tests/test_package.py
git commit -m "Document permanent avatar exit"
```

### Task 3: Full Verification, Installation, and PR Update

**Files:**
- Verify only; no production files should change.

- [ ] **Step 1: Run the complete automated test suite**

Run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\run-tests.ps1
```

Expected: 75 tests PASS, including the four new avatar-menu tests and the updated package assertion.

- [ ] **Step 2: Install the updated 2.1.2 package**

Run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\install.ps1
```

Expected: installer preserves `C:\Users\PS\.codex-voice-brief\config.json` and installs the updated source under the 2.1.2 cache path.

- [ ] **Step 3: Live-test persistent exit with configuration backup**

Back up the current configuration byte-for-byte. Invoke the installed `AvatarApp.disable_and_close()` on a minimal object whose `close()` callback records completion:

```powershell
$homeRoot = Join-Path $env:USERPROFILE '.codex-voice-brief'
$configPath = Join-Path $homeRoot 'config.json'
$backupPath = Join-Path $homeRoot 'config.permanent-exit-live-test-backup.json'
$state = Get-Content -LiteralPath (Join-Path $homeRoot 'install-state.json') -Raw -Encoding UTF8 | ConvertFrom-Json
Copy-Item -LiteralPath $configPath -Destination $backupPath -Force
$backup = Get-Content -LiteralPath $backupPath -Raw -Encoding UTF8 | ConvertFrom-Json
$env:VOICE_BRIEF_PLUGIN_PATH = $state.installedPath

@'
import os
import sys
sys.path.insert(0, os.path.join(os.environ["VOICE_BRIEF_PLUGIN_PATH"], "scripts"))
from avatar_app import AvatarApp
app = object.__new__(AvatarApp)
app.close = lambda: None
app.disable_and_close()
'@ | python -

$deadline = (Get-Date).AddSeconds(5)
do {
    $avatars = @(Get-CimInstance Win32_Process | Where-Object {
        $_.Name -match '^pythonw?\.exe$' -and $_.CommandLine -like '*codex-voice-brief*avatar_app.py*'
    })
    if ($avatars.Count -eq 0) { break }
    Start-Sleep -Milliseconds 100
} while ((Get-Date) -lt $deadline)
if ($avatars.Count -ne 0) { throw 'Avatar did not exit after permanent disable' }

$disabled = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
if ($disabled.enabled -ne $false) { throw 'Master switch was not disabled' }
if (($disabled.speech | ConvertTo-Json -Depth 20 -Compress) -ne ($backup.speech | ConvertTo-Json -Depth 20 -Compress)) { throw 'Speech settings changed' }
if (($disabled.notification | ConvertTo-Json -Depth 20 -Compress) -ne ($backup.notification | ConvertTo-Json -Depth 20 -Compress)) { throw 'Notification settings changed' }
if (($disabled.avatar | ConvertTo-Json -Depth 20 -Compress) -ne ($backup.avatar | ConvertTo-Json -Depth 20 -Compress)) { throw 'Avatar settings changed' }

Copy-Item -LiteralPath $backupPath -Destination $configPath -Force
Remove-Item -LiteralPath $backupPath -Force
if ($backup.enabled) { powershell -NoProfile -ExecutionPolicy Bypass -File .\start-avatar.ps1 }
```

Verify the existing disabled-Hook integration test covers the remaining boundary:

```text
test_disabled_master_switch_skips_all_hook_side_effects ... ok
```

- [ ] **Step 4: Verify installed files, repository state, and tests again**

Compare SHA-256 hashes for installed and source copies of `avatar_app.py`, `hook.py`, `worker.py`, and `plugin.json`. Run `git diff --check`, `git status -sb`, and the complete test suite again. Expected: installed files match, no uncommitted changes, and all tests PASS.

- [ ] **Step 5: Push the branch to update Draft PR #1**

```powershell
git push origin codex/plugin-master-disable
```

Expected: `origin/codex/plugin-master-disable` advances to the final local commit and Draft PR #1 updates automatically.
