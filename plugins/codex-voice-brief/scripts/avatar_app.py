from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import tkinter as tk
    from tkinter import messagebox
except Exception as exc:  # pragma: no cover - depends on host Python build
    from runtime import log_error

    log_error("avatar-tkinter-import", exc)
    raise

from avatar_pack import load_avatar_pack, resolve_state_image
from avatar_state import process_alive, read_avatar_state
from runtime import atomic_write_json, avatar_launch_lock_path, avatar_pid_path, config_path, load_config, log_error, plugin_root, user_home
from windows_hotkey import send_hotkey
from windows_window import set_window_no_activate

TRANSPARENT = "#010203"
BUBBLE_BOTTOM = 138
BUILTIN_BASE_Y = 312
THEMES: Dict[str, Dict[str, str]] = {
    "orbit": {
        "body": "#6757E6",
        "body_dark": "#4636B7",
        "screen": "#201A4D",
        "accent": "#62D9FF",
        "accent2": "#FFE66D",
        "text": "#202032",
        "bubble": "#FFFFFF",
        "shadow": "#D9D7EA",
    },
    "mint": {
        "body": "#30B99A",
        "body_dark": "#16816C",
        "screen": "#123D37",
        "accent": "#A8FFE8",
        "accent2": "#FFD166",
        "text": "#16332E",
        "bubble": "#F7FFFC",
        "shadow": "#CDE9E1",
    },
    "ember": {
        "body": "#F06A55",
        "body_dark": "#AD3E32",
        "screen": "#4A201C",
        "accent": "#FFD5A5",
        "accent2": "#FFF176",
        "text": "#41231F",
        "bubble": "#FFF9F5",
        "shadow": "#F0D7CE",
    },
    "mono": {
        "body": "#555B66",
        "body_dark": "#2D3138",
        "screen": "#15171A",
        "accent": "#F1F3F5",
        "accent2": "#C9CED6",
        "text": "#22252A",
        "bubble": "#FAFAFA",
        "shadow": "#D8DADE",
    },
}


def _round_rect(canvas: tk.Canvas, x1: float, y1: float, x2: float, y2: float, radius: float, **kwargs: Any) -> int:
    radius = min(radius, abs(x2 - x1) / 2, abs(y2 - y1) / 2)
    points = [
        x1 + radius,
        y1,
        x2 - radius,
        y1,
        x2,
        y1,
        x2,
        y1 + radius,
        x2,
        y2 - radius,
        x2,
        y2,
        x2 - radius,
        y2,
        x1 + radius,
        y2,
        x1,
        y2,
        x1,
        y2 - radius,
        x1,
        y1 + radius,
        x1,
        y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=24, **kwargs)


def _short_text(text: str, limit: int) -> str:
    cleaned = " ".join(str(text or "").split())
    return cleaned if len(cleaned) <= limit else cleaned[: max(1, limit - 1)].rstrip() + "…"


class ImageSequence:
    def __init__(self, master: tk.Misc, path: Path, max_width: int, max_height: int) -> None:
        self.frames: List[tk.PhotoImage] = []
        self.path = path
        suffix = path.suffix.lower()
        if suffix == ".gif":
            for index in range(120):
                try:
                    frame = tk.PhotoImage(master=master, file=str(path), format=f"gif -index {index}")
                    self.frames.append(self._fit(frame, max_width, max_height))
                except tk.TclError:
                    break
        else:
            frame = tk.PhotoImage(master=master, file=str(path))
            self.frames.append(self._fit(frame, max_width, max_height))
        if not self.frames:
            raise ValueError(f"无法读取角色图片: {path}")

    @staticmethod
    def _fit(image: tk.PhotoImage, max_width: int, max_height: int) -> tk.PhotoImage:
        width = max(1, image.width())
        height = max(1, image.height())
        factor = max(math.ceil(width / max_width), math.ceil(height / max_height), 1)
        if factor > 1:
            return image.subsample(factor, factor)
        if width < max_width / 3 and height < max_height / 3:
            return image.zoom(2, 2)
        return image

    def frame(self, tick: int) -> tk.PhotoImage:
        return self.frames[(tick // 2) % len(self.frames)]


class AvatarApp:
    def __init__(self) -> None:
        self.config = load_config()
        self.avatar_config = self.config.get("avatar", {})
        self.scale = self._scale_value(self.avatar_config.get("scale", 1.0))
        self.width = int(350 * self.scale)
        self.height = int(440 * self.scale)
        self.root = tk.Tk(className="CodexVoiceBriefAvatar")
        self.root.withdraw()
        self.root.overrideredirect(True)
        self.root.configure(bg=TRANSPARENT)
        self.canvas = tk.Canvas(
            self.root,
            width=self.width,
            height=self.height,
            bg=TRANSPARENT,
            highlightthickness=0,
            bd=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self.tick_count = 0
        self.last_state_mtime = 0.0
        self.last_config_mtime = 0.0
        self.state: Dict[str, Any] = {"status": "idle", "title": "Codex 助手", "text": "准备就绪"}
        self.drag_origin: Optional[Tuple[int, int, int, int]] = None
        self.custom_sequence: Optional[ImageSequence] = None
        self.custom_sequence_key = ""
        self.hidden_by_user = False
        self.dictation_overlay: Optional[Dict[str, Any]] = None
        self.last_double_click_at: Optional[float] = None
        self._closing = False
        self._install_window_behavior()
        self._enable_click_without_focus()
        self._install_bindings()
        self._write_pid()
        self._position_window()
        self.root.deiconify()
        self.root.after(80, self._tick)

    @staticmethod
    def _scale_value(value: Any) -> float:
        try:
            return min(1.6, max(0.65, float(value)))
        except Exception:
            return 1.0

    def _write_pid(self) -> None:
        existing = None
        try:
            existing = int(avatar_pid_path().read_text(encoding="utf-8").strip())
        except Exception:
            pass
        if existing and existing != os.getpid() and process_alive(existing):
            avatar_launch_lock_path().unlink(missing_ok=True)
            raise SystemExit(0)
        avatar_pid_path().parent.mkdir(parents=True, exist_ok=True)
        avatar_pid_path().write_text(str(os.getpid()), encoding="utf-8")
        avatar_launch_lock_path().unlink(missing_ok=True)

    def _install_window_behavior(self) -> None:
        opacity = self.avatar_config.get("opacity", 0.96)
        try:
            self.root.attributes("-alpha", min(1.0, max(0.35, float(opacity))))
        except Exception:
            pass
        try:
            self.root.attributes("-topmost", bool(self.avatar_config.get("always_on_top", True)))
        except Exception:
            pass
        if os.name == "nt":
            try:
                self.root.wm_attributes("-transparentcolor", TRANSPARENT)
            except Exception:
                pass
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def _install_bindings(self) -> None:
        self.canvas.bind("<ButtonPress-1>", self._start_drag)
        self.canvas.bind("<B1-Motion>", self._drag)
        self.canvas.bind("<ButtonRelease-1>", self._stop_drag)
        self.canvas.bind("<Button-3>", self._show_menu)
        self.canvas.bind("<Double-Button-1>", self._handle_double_click)

    def _enable_click_without_focus(self) -> None:
        if os.name != "nt":
            return
        try:
            set_window_no_activate(self.root.winfo_id())
        except Exception as exc:
            log_error("avatar-no-activate", exc)

    def _handle_double_click(self, _event: Optional[tk.Event]) -> None:
        now = time.monotonic()
        last_click = getattr(self, "last_double_click_at", None)
        if last_click is not None and now - last_click < 0.5:
            return
        self.last_double_click_at = now
        action = str(self.avatar_config.get("double_click_action", "disabled"))
        if action == "disabled":
            return
        if action == "open_settings":
            self.open_settings()
            return
        self._trigger_codex_dictation()

    def _trigger_codex_dictation(self) -> None:
        hotkey = str(self.avatar_config.get("dictation_hotkey", "ctrl+alt+f9"))
        try:
            send_hotkey(hotkey)
            now = time.time()
            if getattr(self, "dictation_overlay", None) and self.dictation_overlay.get("status") == "listening":
                self.dictation_overlay = {
                    "status": "transcribing",
                    "title": "正在转写…",
                    "text": "正在整理语音内容。",
                    "updated_at": now,
                    "expires_at": now + 10,
                }
            else:
                self.dictation_overlay = {
                    "status": "listening",
                    "title": "正在聆听",
                    "text": "请说话；再次双击结束听写。",
                    "updated_at": now,
                    "expires_at": None,
                }
        except Exception as exc:
            log_error("avatar-dictation-hotkey", exc)
            self.dictation_overlay = None
            self.state = {
                "status": "failed",
                "title": "无法启动听写",
                "text": "请检查助手与 Codex 的听写快捷键是否一致。",
                "updated_at": time.time(),
                "expires_at": time.time() + 8,
            }

    def _position_window(self) -> None:
        self.root.update_idletasks()
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        position = str(self.avatar_config.get("position", "bottom-right"))
        offset_x = int(self.avatar_config.get("offset_x", 28))
        offset_y = int(self.avatar_config.get("offset_y", 56))
        if position == "bottom-left":
            x, y = offset_x, screen_h - self.height - offset_y
        elif position == "top-left":
            x, y = offset_x, offset_y
        elif position == "top-right":
            x, y = screen_w - self.width - offset_x, offset_y
        else:
            x, y = screen_w - self.width - offset_x, screen_h - self.height - offset_y
        self.root.geometry(f"{self.width}x{self.height}+{max(0, x)}+{max(0, y)}")

    def _start_drag(self, event: tk.Event) -> None:
        self.drag_origin = (event.x_root, event.y_root, self.root.winfo_x(), self.root.winfo_y())

    def _drag(self, event: tk.Event) -> None:
        if not self.drag_origin:
            return
        start_x, start_y, win_x, win_y = self.drag_origin
        self.root.geometry(f"+{win_x + event.x_root - start_x}+{win_y + event.y_root - start_y}")

    def _stop_drag(self, _event: tk.Event) -> None:
        self.drag_origin = None

    def _show_menu(self, event: tk.Event) -> None:
        menu = tk.Menu(self.root, tearoff=0)
        menu.add_command(label="打开设置", command=self.open_settings)
        menu.add_command(label="显示/隐藏", command=self.toggle_hidden)
        menu.add_command(label="打开简报目录", command=self.open_briefs)
        menu.add_separator()
        menu.add_command(label="关闭助手并退出", command=self.disable_and_close)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def open_settings(self) -> None:
        script = plugin_root() / "scripts" / "configure_gui.py"
        try:
            subprocess.Popen([sys.executable, str(script)], close_fds=True)
        except Exception as exc:
            messagebox.showerror("Codex Voice Brief", f"无法打开设置：{exc}")

    def open_briefs(self) -> None:
        path = user_home() / "briefs"
        path.mkdir(parents=True, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(str(path))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(path)])
            else:
                subprocess.Popen(["xdg-open", str(path)])
        except Exception as exc:
            messagebox.showinfo("简报目录", str(path))
            log_error("avatar-open-briefs", exc)

    def toggle_hidden(self) -> None:
        self.hidden_by_user = not self.hidden_by_user
        if self.hidden_by_user:
            self.root.withdraw()
        else:
            self.root.deiconify()

    def _reload_config_if_needed(self) -> None:
        try:
            mtime = config_path().stat().st_mtime
        except OSError:
            mtime = 0.0
        if mtime <= self.last_config_mtime:
            return
        self.last_config_mtime = mtime
        previous_size = (self.width, self.height)
        self.config = load_config()
        self.avatar_config = self.config.get("avatar", {})
        self.scale = self._scale_value(self.avatar_config.get("scale", 1.0))
        self.width = int(350 * self.scale)
        self.height = int(440 * self.scale)
        if previous_size != (self.width, self.height):
            self.canvas.config(width=self.width, height=self.height)
        self._position_window()
        self._install_window_behavior()
        self.custom_sequence = None
        self.custom_sequence_key = ""

    def _reload_state_if_needed(self) -> None:
        path = user_home() / "avatar-state.json"
        try:
            mtime = path.stat().st_mtime
        except OSError:
            mtime = 0.0
        if mtime <= self.last_state_mtime:
            return
        self.last_state_mtime = mtime
        state = read_avatar_state()
        if state:
            self.state = state
            if state.get("status") == "__exit__":
                self.close()
                return
            if not self.hidden_by_user:
                self.root.deiconify()

    def _effective_state(self) -> Dict[str, Any]:
        overlay = getattr(self, "dictation_overlay", None)
        if overlay:
            expires = overlay.get("expires_at")
            if expires is None or time.time() <= float(expires):
                return dict(overlay)
            self.dictation_overlay = None
        state = dict(self.state)
        expires = state.get("expires_at")
        if expires:
            try:
                if time.time() > float(expires):
                    state = {"status": "idle", "title": "Codex 助手", "text": "准备就绪"}
            except Exception:
                pass
        return state

    def _tick(self) -> None:
        next_delay = 100
        try:
            self._reload_config_if_needed()
            self._reload_state_if_needed()
            if not self.config.get("enabled", True) or not self.avatar_config.get("enabled", True):
                self.close()
                return
            state = self._effective_state()
            status = str(state.get("status") or "idle")
            hide_idle = bool(self.avatar_config.get("hide_when_idle", False))
            if hide_idle and status == "idle" and not self.hidden_by_user:
                updated = float(self.state.get("updated_at") or 0)
                timeout = float(self.avatar_config.get("idle_timeout_seconds", 24))
                if updated and time.time() - updated > timeout:
                    self.root.withdraw()
                else:
                    self.root.deiconify()
            elif not self.hidden_by_user:
                self.root.deiconify()
            self.tick_count += 1
            self._draw(state)
        except tk.TclError as exc:
            log_error("avatar-tk", exc)
        except Exception as exc:
            log_error("avatar-tick", exc)
        finally:
            if not getattr(self, "_closing", False):
                try:
                    self.root.after(next_delay, self._tick)
                except tk.TclError:
                    pass

    def _draw(self, state: Dict[str, Any]) -> None:
        self.canvas.delete("all")
        if str(self.avatar_config.get("mode", "builtin")) == "custom" and self.avatar_config.get("custom_pack"):
            if self._draw_custom(state):
                return
        self._draw_builtin(state)

    def _theme(self) -> Dict[str, str]:
        return THEMES.get(str(self.avatar_config.get("theme", "orbit")), THEMES["orbit"])

    def _draw_bubble(self, state: Dict[str, Any], top: float, bottom: float) -> None:
        if not self.avatar_config.get("bubble_enabled", True):
            return
        text = str(state.get("text") or "")
        status = str(state.get("status") or "idle")
        if not text and status == "idle":
            text = "准备就绪"
        limit = int(self.avatar_config.get("bubble_max_chars", 150))
        text = _short_text(text, limit)
        title = _short_text(str(state.get("title") or "Codex 助手"), 40)
        theme = self._theme()
        left, right = 18 * self.scale, self.width - 18 * self.scale
        self.canvas.create_oval(left + 4, top + 8, right + 8, bottom + 12, fill=theme["shadow"], outline="")
        _round_rect(self.canvas, left, top, right, bottom, 20 * self.scale, fill=theme["bubble"], outline="")
        pointer_x = self.width * 0.68
        self.canvas.create_polygon(
            pointer_x - 18 * self.scale,
            bottom - 2,
            pointer_x + 8 * self.scale,
            bottom - 2,
            pointer_x + 1 * self.scale,
            bottom + 20 * self.scale,
            fill=theme["bubble"],
            outline="",
        )
        self.canvas.create_text(
            left + 18 * self.scale,
            top + 16 * self.scale,
            text=title,
            anchor="nw",
            fill=theme["body_dark"],
            font=("Microsoft YaHei UI", max(9, int(11 * self.scale)), "bold"),
        )
        wrapped = "\n".join(textwrap.wrap(text, width=max(15, int(27 / self.scale)), break_long_words=True)[:5])
        self.canvas.create_text(
            left + 18 * self.scale,
            top + 46 * self.scale,
            text=wrapped,
            anchor="nw",
            width=(right - left - 36 * self.scale),
            fill=theme["text"],
            font=("Microsoft YaHei UI", max(9, int(10 * self.scale))),
        )

    def _draw_custom(self, state: Dict[str, Any]) -> bool:
        status = str(state.get("status") or "idle")
        slug = str(self.avatar_config.get("custom_pack") or "")
        try:
            root, manifest = load_avatar_pack(slug)
            path = resolve_state_image(root, manifest, status)
            key = f"{slug}:{path}:{self.width}:{self.height}"
            if key != self.custom_sequence_key:
                self.custom_sequence = ImageSequence(self.root, path, int(self.width * 0.82), int(self.height * 0.55))
                self.custom_sequence_key = key
            self._draw_bubble(state, 8 * self.scale, BUBBLE_BOTTOM * self.scale)
            assert self.custom_sequence is not None
            image = self.custom_sequence.frame(self.tick_count)
            self.canvas.create_image(self.width / 2, self.height * 0.72, image=image, anchor="center")
            return True
        except Exception as exc:
            log_error("avatar-custom-pack", exc)
            return False

    def _draw_builtin(self, state: Dict[str, Any]) -> None:
        theme = self._theme()
        status = str(state.get("status") or "idle")
        self._draw_bubble(state, 8 * self.scale, BUBBLE_BOTTOM * self.scale)
        bob = math.sin(self.tick_count / 5.0) * 3.2 * self.scale
        cx = self.width / 2
        base_y = BUILTIN_BASE_Y * self.scale + bob
        shadow_w = 120 * self.scale + (math.sin(self.tick_count / 5.0) + 1) * 4
        self.canvas.create_oval(
            cx - shadow_w / 2,
            398 * self.scale,
            cx + shadow_w / 2,
            416 * self.scale,
            fill="#000000",
            stipple="gray50",
            outline="",
        )
        # Antenna
        self.canvas.create_line(cx, base_y - 112 * self.scale, cx, base_y - 139 * self.scale, fill=theme["body_dark"], width=max(2, int(4 * self.scale)))
        pulse = 5 + 1.5 * math.sin(self.tick_count / 3.0)
        self.canvas.create_oval(
            cx - pulse * self.scale,
            base_y - (146 + pulse) * self.scale,
            cx + pulse * self.scale,
            base_y - (146 - pulse) * self.scale,
            fill=theme["accent2"],
            outline=theme["body_dark"],
            width=max(1, int(2 * self.scale)),
        )
        # Arms behind body
        arm_y = base_y + 48 * self.scale
        if status == "success":
            left_end, right_end = (cx - 83 * self.scale, arm_y - 52 * self.scale), (cx + 83 * self.scale, arm_y - 52 * self.scale)
        elif status == "failed":
            left_end, right_end = (cx - 82 * self.scale, arm_y + 38 * self.scale), (cx + 82 * self.scale, arm_y + 38 * self.scale)
        elif status == "waiting":
            left_end, right_end = (cx - 72 * self.scale, arm_y - 18 * self.scale), (cx + 75 * self.scale, arm_y - 46 * self.scale)
        else:
            swing = math.sin(self.tick_count / 4.0) * 7 * self.scale
            left_end, right_end = (cx - 78 * self.scale, arm_y + swing), (cx + 78 * self.scale, arm_y - swing)
        for start_x, end in ((cx - 48 * self.scale, left_end), (cx + 48 * self.scale, right_end)):
            self.canvas.create_line(start_x, arm_y, end[0], end[1], fill=theme["body_dark"], width=max(5, int(11 * self.scale)), capstyle=tk.ROUND)
            self.canvas.create_oval(end[0] - 8 * self.scale, end[1] - 8 * self.scale, end[0] + 8 * self.scale, end[1] + 8 * self.scale, fill=theme["accent"], outline=theme["body_dark"], width=max(1, int(2 * self.scale)))
        # Body and head
        _round_rect(
            self.canvas,
            cx - 58 * self.scale,
            base_y + 38 * self.scale,
            cx + 58 * self.scale,
            base_y + 115 * self.scale,
            25 * self.scale,
            fill=theme["body_dark"],
            outline="",
        )
        self.canvas.create_oval(cx - 36 * self.scale, base_y + 66 * self.scale, cx + 36 * self.scale, base_y + 104 * self.scale, fill=theme["body"], outline="")
        _round_rect(
            self.canvas,
            cx - 72 * self.scale,
            base_y - 110 * self.scale,
            cx + 72 * self.scale,
            base_y + 48 * self.scale,
            35 * self.scale,
            fill=theme["body"],
            outline=theme["body_dark"],
            width=max(2, int(4 * self.scale)),
        )
        _round_rect(
            self.canvas,
            cx - 55 * self.scale,
            base_y - 80 * self.scale,
            cx + 55 * self.scale,
            base_y + 18 * self.scale,
            24 * self.scale,
            fill=theme["screen"],
            outline="",
        )
        # Face
        blinking = self.tick_count % 58 in (0, 1)
        eye_y = base_y - 36 * self.scale
        if status == "failed":
            for eye_x in (cx - 25 * self.scale, cx + 25 * self.scale):
                self.canvas.create_line(eye_x - 7 * self.scale, eye_y - 7 * self.scale, eye_x + 7 * self.scale, eye_y + 7 * self.scale, fill=theme["accent"], width=max(2, int(4 * self.scale)))
                self.canvas.create_line(eye_x + 7 * self.scale, eye_y - 7 * self.scale, eye_x - 7 * self.scale, eye_y + 7 * self.scale, fill=theme["accent"], width=max(2, int(4 * self.scale)))
        elif status == "success":
            for eye_x in (cx - 25 * self.scale, cx + 25 * self.scale):
                self.canvas.create_arc(eye_x - 10 * self.scale, eye_y - 3 * self.scale, eye_x + 10 * self.scale, eye_y + 13 * self.scale, start=10, extent=160, style=tk.ARC, outline=theme["accent"], width=max(2, int(4 * self.scale)))
        elif blinking:
            self.canvas.create_line(cx - 35 * self.scale, eye_y, cx - 16 * self.scale, eye_y, fill=theme["accent"], width=max(2, int(4 * self.scale)))
            self.canvas.create_line(cx + 16 * self.scale, eye_y, cx + 35 * self.scale, eye_y, fill=theme["accent"], width=max(2, int(4 * self.scale)))
        else:
            for eye_x in (cx - 25 * self.scale, cx + 25 * self.scale):
                self.canvas.create_oval(eye_x - 7 * self.scale, eye_y - 9 * self.scale, eye_x + 7 * self.scale, eye_y + 9 * self.scale, fill=theme["accent"], outline="")
        mouth_y = base_y - 5 * self.scale
        if status == "success":
            self.canvas.create_arc(cx - 20 * self.scale, mouth_y - 8 * self.scale, cx + 20 * self.scale, mouth_y + 20 * self.scale, start=200, extent=140, style=tk.ARC, outline=theme["accent"], width=max(2, int(4 * self.scale)))
        elif status == "failed":
            self.canvas.create_arc(cx - 18 * self.scale, mouth_y, cx + 18 * self.scale, mouth_y + 22 * self.scale, start=20, extent=140, style=tk.ARC, outline=theme["accent"], width=max(2, int(4 * self.scale)))
        else:
            width = 14 + abs(math.sin(self.tick_count / 4)) * 9 if status in {"working", "testing"} else 14
            self.canvas.create_line(cx - width * self.scale, mouth_y, cx + width * self.scale, mouth_y, fill=theme["accent"], width=max(2, int(4 * self.scale)), capstyle=tk.ROUND)
        self._draw_status_icon(status, cx + 78 * self.scale, base_y - 93 * self.scale, theme)

    def _draw_status_icon(self, status: str, x: float, y: float, theme: Dict[str, str]) -> None:
        if status == "thinking":
            for i, radius in enumerate((4, 6, 8)):
                self.canvas.create_oval(x + i * 14 * self.scale - radius, y - i * 8 * self.scale - radius, x + i * 14 * self.scale + radius, y - i * 8 * self.scale + radius, fill=theme["accent2"], outline=theme["body_dark"])
        elif status == "testing":
            self.canvas.create_line(x, y, x, y + 22 * self.scale, fill=theme["accent2"], width=max(2, int(4 * self.scale)))
            self.canvas.create_polygon(x - 13 * self.scale, y + 40 * self.scale, x + 13 * self.scale, y + 40 * self.scale, x + 6 * self.scale, y + 20 * self.scale, x - 6 * self.scale, y + 20 * self.scale, fill=theme["accent2"], outline=theme["body_dark"])
        elif status == "working":
            self.canvas.create_rectangle(x - 17 * self.scale, y, x + 17 * self.scale, y + 23 * self.scale, fill=theme["accent2"], outline=theme["body_dark"], width=max(1, int(2 * self.scale)))
            for i in range(3):
                self.canvas.create_line(x - 11 * self.scale + i * 10 * self.scale, y + 7 * self.scale, x - 6 * self.scale + i * 10 * self.scale, y + 7 * self.scale, fill=theme["body_dark"], width=max(1, int(2 * self.scale)))
        elif status == "success":
            self.canvas.create_oval(x - 18 * self.scale, y - 5 * self.scale, x + 18 * self.scale, y + 31 * self.scale, fill="#45C780", outline=theme["body_dark"], width=max(1, int(2 * self.scale)))
            self.canvas.create_line(x - 9 * self.scale, y + 12 * self.scale, x - 1 * self.scale, y + 21 * self.scale, x + 11 * self.scale, y + 5 * self.scale, fill="#FFFFFF", width=max(2, int(4 * self.scale)), capstyle=tk.ROUND, joinstyle=tk.ROUND)
        elif status == "failed":
            self.canvas.create_oval(x - 18 * self.scale, y - 5 * self.scale, x + 18 * self.scale, y + 31 * self.scale, fill="#EF5A67", outline=theme["body_dark"], width=max(1, int(2 * self.scale)))
            self.canvas.create_line(x - 8 * self.scale, y + 5 * self.scale, x + 8 * self.scale, y + 21 * self.scale, fill="#FFFFFF", width=max(2, int(4 * self.scale)))
            self.canvas.create_line(x + 8 * self.scale, y + 5 * self.scale, x - 8 * self.scale, y + 21 * self.scale, fill="#FFFFFF", width=max(2, int(4 * self.scale)))
        elif status == "waiting":
            self.canvas.create_text(x, y + 12 * self.scale, text="?", fill=theme["accent2"], font=("Segoe UI", max(15, int(25 * self.scale)), "bold"))

    def disable_and_close(self) -> None:
        try:
            config = load_config()
            config["enabled"] = False
            atomic_write_json(config_path(), config)
        except Exception as exc:
            log_error("avatar-permanent-exit", exc)
            return
        self.close()

    def close(self) -> None:
        if getattr(self, "_closing", False):
            return
        self._closing = True
        try:
            if avatar_pid_path().exists() and avatar_pid_path().read_text(encoding="utf-8").strip() == str(os.getpid()):
                avatar_pid_path().unlink(missing_ok=True)
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self) -> None:
        self.root.mainloop()


def main() -> int:
    if "--self-test" in sys.argv:
        config = load_config()
        assert isinstance(config.get("avatar"), dict)
        print(json.dumps({"ok": True, "home": str(user_home())}, ensure_ascii=False))
        return 0
    try:
        AvatarApp().run()
        return 0
    except SystemExit:
        return 0
    except Exception as exc:
        log_error("avatar-app", exc)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
