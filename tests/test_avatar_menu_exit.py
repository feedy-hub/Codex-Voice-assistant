import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import avatar_app
from avatar_app import AvatarApp


class AvatarMenuExitTests(unittest.TestCase):
    def test_permanent_exit_disables_master_switch_and_preserves_children(self):
        self.assertTrue(hasattr(AvatarApp, "disable_and_close"))
        app = object.__new__(AvatarApp)
        app.close = mock.Mock()
        config = {"enabled": True, "speech": {"enabled": True}, "avatar": {"theme": "orbit"}}
        target = Path("config.json")

        with mock.patch.object(avatar_app, "load_config", return_value=config), mock.patch.object(
            avatar_app, "config_path", return_value=target
        ), mock.patch.object(avatar_app, "atomic_write_json") as write:
            app.disable_and_close()

        self.assertFalse(config["enabled"])
        self.assertEqual(config["speech"], {"enabled": True})
        self.assertEqual(config["avatar"], {"theme": "orbit"})
        write.assert_called_once_with(target, config)
        app.close.assert_called_once_with()

    def test_permanent_exit_keeps_avatar_open_when_config_write_fails(self):
        app = object.__new__(AvatarApp)
        app.close = mock.Mock()
        failure = OSError("write failed")

        with mock.patch.object(avatar_app, "load_config", return_value={"enabled": True}), mock.patch.object(
            avatar_app, "atomic_write_json", side_effect=failure
        ), mock.patch.object(avatar_app, "log_error") as log_error:
            app.disable_and_close()

        log_error.assert_called_once_with("avatar-permanent-exit", failure)
        app.close.assert_not_called()

    def test_temporary_close_does_not_write_configuration(self):
        app = object.__new__(AvatarApp)
        app._closing = False
        app.root = mock.Mock()

        with mock.patch.object(avatar_app, "avatar_pid_path", return_value=Path("missing-avatar.pid")), mock.patch.object(
            avatar_app, "atomic_write_json"
        ) as write:
            app.close()

        write.assert_not_called()
        app.root.destroy.assert_called_once_with()

    def test_context_menu_uses_explicit_permanent_exit_action(self):
        app = object.__new__(AvatarApp)
        app.root = object()
        app.disable_and_close = mock.Mock()
        menu = mock.Mock()
        event = SimpleNamespace(x_root=10, y_root=20)

        with mock.patch.object(avatar_app.tk, "Menu", return_value=menu):
            app._show_menu(event)

        menu.add_command.assert_any_call(label="关闭助手并退出", command=app.disable_and_close)


if __name__ == "__main__":
    unittest.main()
