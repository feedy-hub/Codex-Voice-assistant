import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
PLUGIN = PACKAGE / "plugins" / "codex-voice-brief"
HOOK = PLUGIN / "scripts" / "hook.py"


class HookIntegrationTests(unittest.TestCase):
    def run_hook(self, payload, home, *, enabled=True):
        env = os.environ.copy()
        env["CODEX_VOICE_BRIEF_HOME"] = str(home)
        env["PLUGIN_DATA"] = str(home / "plugin-data")
        env["CODEX_VOICE_BRIEF_SYNC"] = "1"
        config = json.loads((PLUGIN / "config" / "default.json").read_text(encoding="utf-8"))
        config["enabled"] = enabled
        config["speech"]["enabled"] = False
        config["notification"]["enabled"] = False
        config["avatar"]["enabled"] = False
        config["minimum_task_seconds"] = 0
        home.mkdir(parents=True, exist_ok=True)
        (home / "config.json").write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
        completed = subprocess.run(
            [sys.executable, str(HOOK)],
            input=json.dumps(payload, ensure_ascii=False),
            text=True,
            encoding="utf-8",
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            timeout=30,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        return json.loads(completed.stdout)

    def test_start_then_stop_archives_brief(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            base = {"session_id": "s1", "turn_id": "t1", "cwd": str(home)}
            result = self.run_hook({**base, "hook_event_name": "UserPromptSubmit", "prompt": "build it"}, home)
            self.assertTrue(result["continue"])
            result = self.run_hook({
                **base,
                "hook_event_name": "Stop",
                "stop_hook_active": False,
                "last_assistant_message": "已完成插件开发。测试全部通过。下一步：安装验证。",
            }, home)
            self.assertTrue(result["continue"])
            self.assertTrue(list((home / "briefs").rglob("*.json")))
            self.assertTrue(list((home / "briefs").rglob("*.md")))

    def test_tool_hooks_return_valid_empty_json(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            base = {"session_id": "s2", "turn_id": "t2", "cwd": str(home)}
            result = self.run_hook({
                **base,
                "hook_event_name": "PreToolUse",
                "tool_name": "Bash",
                "tool_input": {"command": "pytest -q"},
            }, home)
            self.assertEqual(result, {})
            result = self.run_hook({
                **base,
                "hook_event_name": "PostToolUse",
                "tool_name": "Bash",
                "tool_input": {"command": "pytest -q"},
                "tool_response": {"output": "5 passed"},
            }, home)
            self.assertEqual(result, {})

    def test_utf8_chinese_stop_payload_is_archived(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            payload = {
                "session_id": "utf8",
                "turn_id": "utf8",
                "cwd": str(home),
                "hook_event_name": "Stop",
                "stop_hook_active": False,
                "last_assistant_message": "中文自动简报已经完成，并且能够正确保存。",
            }
            result = self.run_hook(payload, home)
            self.assertTrue(result["continue"])
            self.assertTrue(list((home / "briefs").rglob("*.json")))

    def test_disabled_master_switch_skips_all_hook_side_effects(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            base = {"session_id": "off", "turn_id": "off", "cwd": str(home)}
            payloads = [
                {**base, "hook_event_name": "SessionStart"},
                {**base, "hook_event_name": "UserPromptSubmit", "prompt": "build it"},
                {
                    **base,
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Bash",
                    "tool_input": {"command": "pytest"},
                },
                {
                    **base,
                    "hook_event_name": "PostToolUse",
                    "tool_name": "Bash",
                    "tool_response": {"output": "ok"},
                },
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


if __name__ == "__main__":
    unittest.main()
