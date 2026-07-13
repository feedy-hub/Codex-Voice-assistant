import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import tts


class EdgeRoutingTests(unittest.TestCase):
    def setUp(self):
        self.plugin = SCRIPTS.parent
        self.edge_config = {
            "speech": {
                "enabled": True,
                "engine": "edge",
                "edge_voice": "zh-CN-XiaoxiaoNeural",
                "edge_pitch_hz": 2,
                "rate": 1,
                "volume": 100,
                "voice_contains": "",
            }
        }

    def test_edge_success_does_not_call_sapi(self):
        with patch.object(tts.platform, "system", return_value="Windows"), patch.object(
            tts, "_edge_speak", return_value=True
        ) as edge, patch.object(tts, "_system_speak", return_value=True) as system:
            self.assertTrue(tts.speak("任务完成", self.edge_config, self.plugin))
        edge.assert_called_once()
        system.assert_not_called()

    def test_edge_failure_falls_back_to_sapi_once(self):
        with patch.object(tts.platform, "system", return_value="Windows"), patch.object(
            tts, "_edge_speak", return_value=False
        ) as edge, patch.object(tts, "_system_speak", return_value=True) as system:
            self.assertTrue(tts.speak("任务完成", self.edge_config, self.plugin))
        edge.assert_called_once()
        system.assert_called_once()
        self.assertEqual(system.call_args.args[0], "任务完成")

    def test_system_engine_skips_edge(self):
        config = {"speech": {**self.edge_config["speech"], "engine": "system"}}
        with patch.object(tts.platform, "system", return_value="Windows"), patch.object(
            tts, "_edge_speak", return_value=True
        ) as edge, patch.object(tts, "_system_speak", return_value=True) as system:
            self.assertTrue(tts.speak("任务完成", config, self.plugin))
        edge.assert_not_called()
        system.assert_called_once()

    def test_disabled_engine_calls_neither(self):
        config = {"speech": {**self.edge_config["speech"], "engine": "disabled"}}
        with patch.object(tts.platform, "system", return_value="Windows"), patch.object(
            tts, "_edge_speak", return_value=True
        ) as edge, patch.object(tts, "_system_speak", return_value=True) as system:
            self.assertTrue(tts.speak("任务完成", config, self.plugin))
        edge.assert_not_called()
        system.assert_not_called()

    def test_windows_process_options_hide_console(self):
        options = tts._windows_process_options()
        self.assertEqual(options["creationflags"] & subprocess.CREATE_NO_WINDOW, subprocess.CREATE_NO_WINDOW)
        self.assertEqual(options["startupinfo"].dwFlags & subprocess.STARTF_USESHOWWINDOW, subprocess.STARTF_USESHOWWINDOW)
        self.assertEqual(options["startupinfo"].wShowWindow, subprocess.SW_HIDE)


if __name__ == "__main__":
    unittest.main()
