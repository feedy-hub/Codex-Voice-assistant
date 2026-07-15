import json
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
PLUGIN = PACKAGE / "plugins" / "codex-voice-brief"


class PackageTests(unittest.TestCase):
    def test_manifest_and_hooks(self):
        manifest = json.loads((PLUGIN / ".codex-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["name"], "codex-voice-brief")
        self.assertEqual(manifest["version"], "2.1.2")
        self.assertEqual(manifest["hooks"], "./hooks/hooks.json")
        hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(set(hooks), {"SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop"})
        for groups in hooks.values():
            for group in groups:
                for handler in group["hooks"]:
                    self.assertEqual(handler["type"], "command")
                    self.assertIn("PLUGIN_ROOT", handler["command"])
                    self.assertIn("PLUGIN_ROOT", handler["commandWindows"])
                    self.assertTrue(handler["commandWindows"].startswith('python '))
                    self.assertNotIn("powershell", handler["commandWindows"].lower())

    def test_example_avatar_pack_exists(self):
        self.assertTrue((PACKAGE / "examples" / "sample-avatar-pack.zip").is_file())
        manifest = json.loads((PACKAGE / "examples" / "avatar-pack-template" / "avatar.json").read_text(encoding="utf-8"))
        self.assertIn("idle", manifest["states"])
        for filename in manifest["states"].values():
            self.assertTrue((PACKAGE / "examples" / "avatar-pack-template" / filename).is_file())

    def test_install_files_exist(self):
        for filename in (
            "install.cmd",
            "configure.cmd",
            "test-avatar.cmd",
            "test-voice.cmd",
            "start-avatar.cmd",
            "uninstall.cmd",
            "README_INSTALL.md",
            "CUSTOM_AVATAR_GUIDE.md",
        ):
            self.assertTrue((PACKAGE / filename).exists(), filename)

    def test_installer_provisions_pinned_edge_tts(self):
        installer = (PACKAGE / "install.ps1").read_text(encoding="utf-8")
        self.assertIn("import edge_tts", installer)
        self.assertIn("edge-tts==7.2.8", installer)
        self.assertIn('"-m", "pip", "install"', installer)

    def test_installer_prefers_a_plugin_capable_user_codex_cli(self):
        installer = (PACKAGE / "install.ps1").read_text(encoding="utf-8")
        self.assertIn("function Get-CodexCommand", installer)
        self.assertIn("OpenAI\\Codex\\bin", installer)
        self.assertIn("plugin list --json", installer)

    def test_uninstaller_only_force_stops_verified_avatar_process(self):
        script = (PACKAGE / "uninstall.ps1").read_text(encoding="utf-8")
        self.assertIn('"__exit__"', script)
        self.assertIn("Get-CimInstance Win32_Process", script)
        self.assertIn("avatar_app.py", script)

    def test_readmes_document_master_switch(self):
        self.assertIn("总开关", (PACKAGE / "README.md").read_text(encoding="utf-8"))
        self.assertIn("master switch", (PACKAGE / "README_EN.md").read_text(encoding="utf-8").lower())
        self.assertIn("关闭助手并退出", (PACKAGE / "README.md").read_text(encoding="utf-8"))
        self.assertIn("disable the assistant and exit", (PACKAGE / "README_EN.md").read_text(encoding="utf-8").lower())


if __name__ == "__main__":
    unittest.main()
