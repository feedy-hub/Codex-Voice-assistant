import sys
import ctypes
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))


class WindowsHotkeyTests(unittest.TestCase):
    def test_win32_input_structure_has_native_size(self):
        from windows_hotkey import input_structure_size

        expected = 40 if ctypes.sizeof(ctypes.c_void_p) == 8 else 28
        self.assertEqual(input_structure_size(), expected)

    def test_parses_modifiers_and_space(self):
        from windows_hotkey import parse_hotkey

        self.assertEqual(parse_hotkey("ctrl+shift+space"), [0x11, 0x10, 0x20])

    def test_accepts_aliases_and_case(self):
        from windows_hotkey import parse_hotkey

        self.assertEqual(parse_hotkey("Control + WIN + A"), [0x11, 0x5B, 0x41])

    def test_rejects_duplicate_or_multiple_main_keys(self):
        from windows_hotkey import parse_hotkey

        for value in ("ctrl+ctrl+a", "ctrl+a+b", "ctrl"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    parse_hotkey(value)

    def test_sends_key_down_then_reverse_key_up(self):
        from windows_hotkey import send_hotkey

        captured = []
        send_hotkey("ctrl+shift+space", sender=lambda events: captured.extend(events))

        self.assertEqual(
            captured,
            [
                (0x11, False),
                (0x10, False),
                (0x20, False),
                (0x20, True),
                (0x10, True),
                (0x11, True),
            ],
        )


if __name__ == "__main__":
    unittest.main()
