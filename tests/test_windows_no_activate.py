import sys
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))


class WindowsNoActivateTests(unittest.TestCase):
    def test_adds_no_activate_without_removing_existing_styles(self):
        from windows_window import WS_EX_NOACTIVATE, set_window_no_activate

        written = []
        root_handle = set_window_no_activate(
            10,
            get_root=lambda handle: 20,
            get_style=lambda handle: 0x00000080,
            set_style=lambda handle, style: written.append((handle, style)),
        )

        self.assertEqual(root_handle, 20)
        self.assertEqual(written, [(20, 0x00000080 | WS_EX_NOACTIVATE)])


if __name__ == "__main__":
    unittest.main()
