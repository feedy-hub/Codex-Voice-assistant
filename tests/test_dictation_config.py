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


class DictationConfigTests(unittest.TestCase):
    def test_default_config_enables_double_click_dictation(self):
        config = json.loads((PLUGIN / "config" / "default.json").read_text(encoding="utf-8"))

        self.assertEqual(config["avatar"]["double_click_action"], "codex_dictation")
        self.assertEqual(config["avatar"]["dictation_hotkey"], "ctrl+alt+f9")

    def test_settings_load_and_collect_dictation_fields_in_memory(self):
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
                    self.assertIn("avatar.double_click_action", app.vars)
                    self.assertIn("avatar.dictation_hotkey", app.vars)
                    app.vars["avatar.double_click_action"].set("打开设置")
                    app.vars["avatar.dictation_hotkey"].set("win+shift+d")
                    app._collect()
                    self.assertEqual(app.config["avatar"]["double_click_action"], "open_settings")
                    self.assertEqual(app.config["avatar"]["dictation_hotkey"], "win+shift+d")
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
