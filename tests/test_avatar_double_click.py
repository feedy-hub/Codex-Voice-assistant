import sys
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import avatar_app
from avatar_app import AvatarApp


class AvatarDoubleClickTests(unittest.TestCase):
    def make_app(self, action="codex_dictation", hotkey="ctrl+shift+space"):
        app = object.__new__(AvatarApp)
        app.avatar_config = {
            "double_click_action": action,
            "dictation_hotkey": hotkey,
        }
        app.state = {"status": "idle", "title": "Codex 助手", "text": "准备就绪"}
        return app

    def test_double_click_triggers_configured_dictation_hotkey(self):
        app = self.make_app()
        sent = []

        with patch.object(avatar_app, "send_hotkey", side_effect=sent.append):
            app._handle_double_click(None)

        self.assertEqual(sent, ["ctrl+shift+space"])

    def test_dictation_toggle_shows_listening_then_transcribing(self):
        app = self.make_app()
        app.state = {"status": "working", "title": "任务处理中", "text": "原始任务状态"}

        with patch.object(avatar_app, "send_hotkey"):
            app._trigger_codex_dictation()
            listening = dict(app.dictation_overlay)
            app._trigger_codex_dictation()
            transcribing = dict(app.dictation_overlay)

        self.assertEqual(listening["status"], "listening")
        self.assertEqual(app._effective_state()["status"], "transcribing")
        self.assertEqual(transcribing["status"], "transcribing")
        self.assertGreater(transcribing["expires_at"], transcribing["updated_at"])

    def test_expired_dictation_overlay_restores_hook_state(self):
        app = self.make_app()
        app.state = {"status": "working", "title": "任务处理中", "text": "原始任务状态"}
        app.dictation_overlay = {"status": "transcribing", "expires_at": 0}

        self.assertEqual(app._effective_state()["status"], "working")
        self.assertIsNone(app.dictation_overlay)

    def test_open_settings_compatibility_action_is_preserved(self):
        app = self.make_app(action="open_settings")
        opened = []
        app.open_settings = lambda: opened.append(True)

        app._handle_double_click(None)

        self.assertEqual(opened, [True])

    def test_disabled_double_click_does_not_trigger_dictation(self):
        app = self.make_app(action="disabled")

        with patch.object(avatar_app, "send_hotkey") as send_hotkey:
            app._handle_double_click(None)

        send_hotkey.assert_not_called()
        self.assertIsNone(getattr(app, "dictation_overlay", None))

    def test_duplicate_double_click_events_are_debounced(self):
        app = self.make_app()
        triggered = []
        app._trigger_codex_dictation = lambda: triggered.append(True)

        with patch.object(avatar_app.time, "monotonic", side_effect=[100.0, 100.1]):
            app._handle_double_click(None)
            app._handle_double_click(None)

        self.assertEqual(triggered, [True])

    def test_invalid_hotkey_is_logged_and_shown_without_raising(self):
        app = self.make_app(hotkey="ctrl")
        logged = []

        with patch.object(avatar_app, "send_hotkey", side_effect=ValueError("bad hotkey")), patch.object(
            avatar_app, "log_error", side_effect=lambda component, exc: logged.append((component, str(exc)))
        ):
            app._handle_double_click(None)

        self.assertEqual(logged, [("avatar-dictation-hotkey", "bad hotkey")])
        self.assertEqual(app.state["status"], "failed")
        self.assertIn("快捷键", app.state["text"])
        self.assertIsNone(getattr(app, "dictation_overlay", None))

    def test_avatar_window_is_marked_no_activate(self):
        app = self.make_app()
        app.root = type("FakeRoot", (), {"winfo_id": lambda self: 4321})()
        handles = []

        with patch.object(avatar_app, "set_window_no_activate", side_effect=handles.append):
            app._enable_click_without_focus()

        self.assertEqual(handles, [4321])


if __name__ == "__main__":
    unittest.main()
