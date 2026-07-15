import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


PACKAGE = Path(__file__).resolve().parents[1]
PLUGIN = PACKAGE / "plugins" / "codex-voice-brief"
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))

import avatar_state


class MasterSwitchTests(unittest.TestCase):
    def test_stop_avatar_requests_exit_and_cleans_runtime_files(self):
        with tempfile.TemporaryDirectory() as temp:
            old_home = os.environ.get("CODEX_VOICE_BRIEF_HOME")
            os.environ["CODEX_VOICE_BRIEF_HOME"] = temp
            try:
                avatar_state.avatar_pid_path().write_text("42", encoding="utf-8")
                avatar_state.avatar_launch_lock_path().write_text("42", encoding="utf-8")
                with mock.patch.object(avatar_state, "process_alive", side_effect=[True, False]), mock.patch.object(
                    avatar_state, "request_avatar_exit"
                ) as request_exit:
                    self.assertTrue(avatar_state.stop_avatar(timeout_seconds=0.1, poll_interval=0))
                request_exit.assert_called_once_with()
                self.assertFalse(avatar_state.avatar_pid_path().exists())
                self.assertFalse(avatar_state.avatar_launch_lock_path().exists())
            finally:
                if old_home is None:
                    os.environ.pop("CODEX_VOICE_BRIEF_HOME", None)
                else:
                    os.environ["CODEX_VOICE_BRIEF_HOME"] = old_home

    def test_stop_avatar_cleans_stale_pid_without_signalling(self):
        with mock.patch.object(avatar_state, "_read_pid", return_value=99), mock.patch.object(
            avatar_state, "process_alive", return_value=False
        ), mock.patch.object(avatar_state, "request_avatar_exit") as request_exit, mock.patch.object(
            avatar_state, "_clear_avatar_runtime_files"
        ) as clear_files:
            self.assertTrue(avatar_state.stop_avatar())
        request_exit.assert_not_called()
        clear_files.assert_called_once_with()

    def test_settings_save_disabled_stops_without_restarting_avatar(self):
        import configure_gui

        with tempfile.TemporaryDirectory() as temp:
            old_home = os.environ.get("CODEX_VOICE_BRIEF_HOME")
            os.environ["CODEX_VOICE_BRIEF_HOME"] = temp
            app = None
            try:
                app = configure_gui.SettingsApp()
                app.root.withdraw()
                app.vars["enabled"].set(False)
                with mock.patch.object(configure_gui, "stop_avatar") as stop, mock.patch.object(
                    configure_gui, "ensure_avatar_running"
                ) as start, mock.patch.object(configure_gui.messagebox, "showinfo"):
                    app.save()
                stop.assert_called_once_with()
                start.assert_not_called()
                saved = json.loads((Path(temp) / "config.json").read_text(encoding="utf-8"))
                self.assertFalse(saved["enabled"])
            finally:
                if app is not None:
                    app.root.destroy()
                if old_home is None:
                    os.environ.pop("CODEX_VOICE_BRIEF_HOME", None)
                else:
                    os.environ["CODEX_VOICE_BRIEF_HOME"] = old_home

    def test_settings_save_enabled_starts_avatar(self):
        import configure_gui

        with tempfile.TemporaryDirectory() as temp:
            old_home = os.environ.get("CODEX_VOICE_BRIEF_HOME")
            os.environ["CODEX_VOICE_BRIEF_HOME"] = temp
            app = None
            try:
                app = configure_gui.SettingsApp()
                app.root.withdraw()
                app.vars["enabled"].set(True)
                with mock.patch.object(configure_gui, "stop_avatar") as stop, mock.patch.object(
                    configure_gui, "ensure_avatar_running"
                ) as start, mock.patch.object(configure_gui, "write_avatar_state"), mock.patch.object(
                    configure_gui.messagebox, "showinfo"
                ):
                    app.save()
                start.assert_called_once_with(app.config)
                stop.assert_not_called()
            finally:
                if app is not None:
                    app.root.destroy()
                if old_home is None:
                    os.environ.pop("CODEX_VOICE_BRIEF_HOME", None)
                else:
                    os.environ["CODEX_VOICE_BRIEF_HOME"] = old_home

    def test_worker_drops_job_when_master_switch_is_disabled(self):
        import worker

        with tempfile.TemporaryDirectory() as temp:
            job_path = Path(temp) / "job.json"
            job_path.write_text(json.dumps({"notify": True, "speak": True}), encoding="utf-8")
            with mock.patch.object(sys, "argv", ["worker.py", str(job_path)]), mock.patch.object(
                worker, "load_config", return_value={"enabled": False}
            ), mock.patch.object(worker, "notify") as notify, mock.patch.object(worker, "speak") as speak:
                self.assertEqual(worker.main(), 0)
            notify.assert_not_called()
            speak.assert_not_called()
            self.assertFalse(job_path.exists())


if __name__ == "__main__":
    unittest.main()
