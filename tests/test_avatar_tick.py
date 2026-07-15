import sys
import tkinter as tk
import unittest
from pathlib import Path
from unittest import mock


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from avatar_app import AvatarApp


class FakeRoot:
    def __init__(self):
        self.after_calls = []

    def deiconify(self):
        pass

    def withdraw(self):
        pass

    def after(self, delay, callback):
        self.after_calls.append((delay, callback))


class AvatarTickTests(unittest.TestCase):
    def test_disabled_master_switch_closes_avatar_and_stops_polling(self):
        app = object.__new__(AvatarApp)
        app.root = FakeRoot()
        app.config = {"enabled": False}
        app.avatar_config = {"enabled": True}
        app._closing = False
        app._reload_config_if_needed = lambda: None
        app._reload_state_if_needed = lambda: None
        app.close = mock.Mock(side_effect=lambda: setattr(app, "_closing", True))

        app._tick()

        app.close.assert_called_once_with()
        self.assertEqual(app.root.after_calls, [])

    def test_tcl_error_does_not_stop_future_state_polling(self):
        app = object.__new__(AvatarApp)
        app.root = FakeRoot()
        app.config = {"enabled": True}
        app.avatar_config = {"enabled": True, "hide_when_idle": False}
        app.hidden_by_user = False
        app.state = {"status": "working", "updated_at": 0}
        app.tick_count = 0
        app._reload_config_if_needed = lambda: None
        app._reload_state_if_needed = lambda: None
        app._effective_state = lambda: dict(app.state)
        app._draw = lambda _state: (_ for _ in ()).throw(tk.TclError("render failed"))

        app._tick()

        self.assertEqual(len(app.root.after_calls), 1)
        self.assertEqual(app.root.after_calls[0][0], 100)


if __name__ == "__main__":
    unittest.main()
