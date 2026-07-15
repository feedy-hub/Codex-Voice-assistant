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


if __name__ == "__main__":
    unittest.main()
