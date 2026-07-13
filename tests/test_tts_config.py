import json
import os
import sys
import tempfile
import unittest
from pathlib import Path


PACKAGE = Path(__file__).resolve().parents[1]
PLUGIN = PACKAGE / "plugins" / "codex-voice-brief"
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))

from configure_gui import SettingsApp


class TtsConfigTests(unittest.TestCase):
    def test_default_config_uses_xiaoxiao_edge_voice(self):
        config = json.loads((PLUGIN / "config" / "default.json").read_text(encoding="utf-8"))
        speech = config["speech"]
        self.assertEqual(speech["engine"], "edge")
        self.assertEqual(speech["edge_voice"], "zh-CN-XiaoxiaoNeural")
        self.assertEqual(speech["edge_pitch_hz"], 2)

    def test_settings_load_and_collect_edge_fields_in_memory(self):
        with tempfile.TemporaryDirectory() as temp:
            old_home = os.environ.get("CODEX_VOICE_BRIEF_HOME")
            os.environ["CODEX_VOICE_BRIEF_HOME"] = temp
            try:
                config = json.loads((PLUGIN / "config" / "default.json").read_text(encoding="utf-8"))
                config_path = Path(temp) / "config.json"
                config_path.write_text(json.dumps(config), encoding="utf-8")
                before = config_path.read_bytes()
                app = SettingsApp()
                app.root.withdraw()
                try:
                    self.assertIn("speech.engine", app.vars)
                    self.assertIn("speech.edge_voice", app.vars)
                    self.assertIn("speech.edge_pitch_hz", app.vars)
                    app.vars["speech.engine"].set("Windows SAPI")
                    app.vars["speech.edge_voice"].set("zh-CN-XiaoyiNeural")
                    app.vars["speech.edge_pitch_hz"].set(4)
                    app._collect()
                    self.assertEqual(app.config["speech"]["engine"], "system")
                    self.assertEqual(app.config["speech"]["edge_voice"], "zh-CN-XiaoyiNeural")
                    self.assertEqual(app.config["speech"]["edge_pitch_hz"], 4)
                    self.assertEqual(config_path.read_bytes(), before)
                finally:
                    app.root.destroy()
            finally:
                if old_home is None:
                    os.environ.pop("CODEX_VOICE_BRIEF_HOME", None)
                else:
                    os.environ["CODEX_VOICE_BRIEF_HOME"] = old_home


if __name__ == "__main__":
    unittest.main()
