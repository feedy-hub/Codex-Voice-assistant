import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
PLUGIN = PACKAGE / "plugins" / "codex-voice-brief"
SCRIPTS = PLUGIN / "scripts"

import sys
sys.path.insert(0, str(SCRIPTS))

from avatar_pack import import_avatar_zip, load_avatar_pack, resolve_state_image
from avatar_state import read_avatar_state, write_avatar_state
from runtime import load_config


class AvatarTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name)
        self.old_home = os.environ.get("CODEX_VOICE_BRIEF_HOME")
        os.environ["CODEX_VOICE_BRIEF_HOME"] = str(self.home)

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("CODEX_VOICE_BRIEF_HOME", None)
        else:
            os.environ["CODEX_VOICE_BRIEF_HOME"] = self.old_home
        self.temp.cleanup()

    def test_default_config_contains_avatar(self):
        config = load_config()
        self.assertTrue(config["avatar"]["enabled"])
        self.assertEqual(config["avatar"]["theme"], "orbit")

    def test_v1_config_is_upgraded_by_deep_merge(self):
        self.home.mkdir(parents=True, exist_ok=True)
        (self.home / "config.json").write_text(json.dumps({
            "enabled": True,
            "speech": {"enabled": False}
        }), encoding="utf-8")
        config = load_config()
        self.assertFalse(config["speech"]["enabled"])
        self.assertIn("avatar", config)
        self.assertEqual(config["avatar"]["theme"], "orbit")

    def test_avatar_state_round_trip(self):
        write_avatar_state("testing", title="Running tests", text="pytest", duration_seconds=12)
        state = read_avatar_state()
        self.assertEqual(state["status"], "testing")
        self.assertEqual(state["title"], "Running tests")
        self.assertGreater(state["expires_at"], state["updated_at"])

    def _write_ppm(self, path: Path, rgb=(103, 87, 230)):
        path.write_bytes(f"P6\n2 2\n255\n".encode("ascii") + bytes(rgb) * 4)

    def test_import_custom_avatar_pack(self):
        source = self.home / "source"
        source.mkdir()
        self._write_ppm(source / "idle.ppm")
        self._write_ppm(source / "success.ppm", (69, 199, 128))
        (source / "avatar.json").write_text(json.dumps({
            "name": "Test Bot",
            "display_name": "测试机器人",
            "states": {"idle": "idle.ppm", "success": "success.ppm"},
        }, ensure_ascii=False), encoding="utf-8")
        archive = self.home / "test-bot.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            for item in source.iterdir():
                zf.write(item, item.name)
        slug, destination, manifest = import_avatar_zip(archive)
        self.assertTrue(destination.exists())
        self.assertEqual(manifest["display_name"], "测试机器人")
        root, loaded = load_avatar_pack(slug)
        self.assertEqual(resolve_state_image(root, loaded, "success").name, "success.ppm")
        self.assertEqual(resolve_state_image(root, loaded, "testing").name, "idle.ppm")

    def test_zip_path_traversal_is_rejected(self):
        archive = self.home / "bad.zip"
        with zipfile.ZipFile(archive, "w") as zf:
            zf.writestr("../escape.txt", "bad")
            zf.writestr("avatar.json", '{"name":"bad","states":{"idle":"idle.ppm"}}')
            zf.writestr("idle.ppm", "P3\n1 1\n255\n0 0 0")
        with self.assertRaises(ValueError):
            import_avatar_zip(archive)


if __name__ == "__main__":
    unittest.main()
