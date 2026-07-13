import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import hook


class HookPayloadTests(unittest.TestCase):
    def test_unescaped_control_character_does_not_stall_avatar(self):
        raw = '{"hook_event_name":"Stop","last_assistant_message":"line one\nline two"}'
        with patch("sys.stdin", io.StringIO(raw)):
            payload = hook.read_payload()
        self.assertEqual(payload["hook_event_name"], "Stop")
        self.assertEqual(payload["last_assistant_message"], "line one\nline two")

    def test_working_status_uses_readable_chinese(self):
        status, text = hook._tool_action({"tool_name": "Bash", "tool_input": {"command": "edit file"}})
        self.assertEqual(status, "working")
        self.assertEqual(text, "正在修改文件。")

    def test_payload_file_preserves_long_chinese_stop_message(self):
        payload = {
            "hook_event_name": "Stop",
            "last_assistant_message": "中文完成消息。" * 3000,
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "payload.json"
            path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            with patch.object(sys, "argv", ["hook.py", "--payload-file", str(path)]):
                parsed = hook.read_payload()
        self.assertEqual(parsed, payload)


if __name__ == "__main__":
    unittest.main()
