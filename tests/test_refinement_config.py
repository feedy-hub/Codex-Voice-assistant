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


class RefinementConfigTests(unittest.TestCase):
    def test_default_config_is_safe_and_bounded(self):
        config = json.loads((PLUGIN / "config" / "default.json").read_text(encoding="utf-8"))
        refinement = config["speech_refinement"]
        self.assertFalse(refinement["enabled"])
        self.assertEqual(refinement["api_key_env"], "CODEX_VOICE_BRIEF_API_KEY")
        self.assertEqual(refinement["candidate_max_chars"], 2000)
        self.assertEqual(refinement["speech_min_chars"], 60)
        self.assertEqual(refinement["speech_max_chars"], 120)
        self.assertTrue(refinement["cache_enabled"])
        self.assertNotIn("api_key", refinement)

    def test_settings_load_and_collect_refinement_fields_in_memory(self):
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
                    names = {
                        "refinement.enabled",
                        "refinement.base_url",
                        "refinement.model",
                        "refinement.api_key_env",
                        "refinement.timeout_seconds",
                        "refinement.candidate_max_chars",
                        "refinement.speech_min_chars",
                        "refinement.speech_max_chars",
                        "refinement.cache_enabled",
                    }
                    self.assertTrue(names.issubset(app.vars))
                    app.vars["refinement.enabled"].set(True)
                    app.vars["refinement.base_url"].set("https://api.example.test/v1")
                    app.vars["refinement.model"].set("small-model")
                    app.vars["refinement.api_key_env"].set("MY_BRIEF_KEY")
                    app.vars["refinement.timeout_seconds"].set(4)
                    app.vars["refinement.candidate_max_chars"].set(1800)
                    app.vars["refinement.speech_min_chars"].set(50)
                    app.vars["refinement.speech_max_chars"].set(100)
                    app.vars["refinement.cache_enabled"].set(False)
                    app._collect()
                    refinement = app.config["speech_refinement"]
                    self.assertTrue(refinement["enabled"])
                    self.assertEqual(refinement["base_url"], "https://api.example.test/v1")
                    self.assertEqual(refinement["model"], "small-model")
                    self.assertEqual(refinement["api_key_env"], "MY_BRIEF_KEY")
                    self.assertEqual(refinement["timeout_seconds"], 4)
                    self.assertEqual(refinement["candidate_max_chars"], 1800)
                    self.assertEqual(refinement["speech_min_chars"], 50)
                    self.assertEqual(refinement["speech_max_chars"], 100)
                    self.assertFalse(refinement["cache_enabled"])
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
