import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import tts


class TtsEncodingTests(unittest.TestCase):
    def test_windows_tts_uses_utf8_file_instead_of_stdin(self):
        captured = {}

        def fake_run(args, **kwargs):
            text_path = Path(args[args.index("-TextFile") + 1])
            captured["text"] = text_path.read_text(encoding="utf-8")
            captured["input"] = kwargs.get("input")
            return subprocess.CompletedProcess(args, 0, "", "")

        config = {"speech": {"enabled": True, "engine": "system", "rate": 1, "volume": 100}}
        with patch.object(tts.platform, "system", return_value="Windows"), patch.object(
            tts.shutil, "which", return_value="powershell.exe"
        ), patch.object(tts.subprocess, "run", side_effect=fake_run):
            self.assertTrue(tts.speak("你好，这是中文语音测试。", config, SCRIPTS.parent))

        self.assertEqual(captured["text"], "你好，这是中文语音测试。")
        self.assertIsNone(captured["input"])


if __name__ == "__main__":
    unittest.main()
