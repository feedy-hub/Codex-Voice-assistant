import sys
import tkinter as tk
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "plugins" / "codex-voice-brief" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import avatar_app


class AvatarLayoutTests(unittest.TestCase):
    def test_builtin_avatar_does_not_touch_bubble_pointer(self):
        bubble_bottom = getattr(avatar_app, "BUBBLE_BOTTOM", 155)
        base_y = getattr(avatar_app, "BUILTIN_BASE_Y", 300)
        pointer_bottom = bubble_bottom + 20
        antenna_top = base_y - 139
        self.assertGreaterEqual(antenna_top - pointer_bottom, 12)

    def test_bubble_uses_only_canvas_supported_text_options(self):
        root = tk.Tk()
        root.withdraw()
        try:
            app = object.__new__(avatar_app.AvatarApp)
            app.scale = 1.0
            app.width = 350
            app.avatar_config = {"bubble_enabled": True, "bubble_max_chars": 150, "theme": "orbit"}
            app.canvas = tk.Canvas(root, width=350, height=440)
            app.canvas.pack()
            app._draw_bubble({"status": "working", "title": "正在处理", "text": "状态更新测试。"}, 8, 138)
            root.update_idletasks()
            self.assertGreater(len(app.canvas.find_all()), 0)
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
