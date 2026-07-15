from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any, Dict

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from avatar_pack import import_avatar_zip, list_avatar_packs
from avatar_state import ensure_avatar_running, stop_avatar, write_avatar_state
from runtime import atomic_write_json, config_path, load_config, plugin_root, user_home
from tts import speak

THEME_LABELS = {
    "轨道紫": "orbit",
    "薄荷绿": "mint",
    "暖焰橙": "ember",
    "黑白灰": "mono",
}
POSITION_LABELS = {
    "右下角": "bottom-right",
    "左下角": "bottom-left",
    "右上角": "top-right",
    "左上角": "top-left",
}
SPEECH_ENGINE_LABELS = {
    "Edge Neural（推荐）": "edge",
    "Windows SAPI": "system",
    "禁用": "disabled",
}


DOUBLE_CLICK_ACTION_LABELS = {
    "无操作": "disabled",
    "启动/停止 Codex 听写": "codex_dictation",
    "打开设置": "open_settings",
}


class SettingsApp:
    def __init__(self) -> None:
        self.config = load_config()
        self.root = tk.Tk(className="CodexVoiceBriefSettings")
        self.root.title("Codex Voice Brief Avatar 设置")
        self.root.geometry("780x660")
        self.root.minsize(720, 600)
        self.root.option_add("*Font", ("Microsoft YaHei UI", 10))
        self.vars: Dict[str, tk.Variable] = {}
        self.pack_map: Dict[str, str] = {}
        self._build()
        self._load_values()

    def _var(self, name: str, kind: str = "string") -> tk.Variable:
        if kind == "bool":
            value: tk.Variable = tk.BooleanVar(self.root)
        elif kind == "int":
            value = tk.IntVar(self.root)
        elif kind == "double":
            value = tk.DoubleVar(self.root)
        else:
            value = tk.StringVar(self.root)
        self.vars[name] = value
        return value

    def _build(self) -> None:
        outer = ttk.Frame(self.root, padding=14)
        outer.pack(fill="both", expand=True)
        header = ttk.Frame(outer)
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="Codex Voice Brief Avatar", font=("Microsoft YaHei UI", 18, "bold")).pack(side="left")
        ttk.Label(header, text="简报 · 语音 · 桌面形象", foreground="#666666").pack(side="left", padx=12, pady=(6, 0))

        notebook = ttk.Notebook(outer)
        notebook.pack(fill="both", expand=True)
        avatar_tab = ttk.Frame(notebook, padding=16)
        voice_tab = ttk.Frame(notebook, padding=16)
        refinement_tab = ttk.Frame(notebook, padding=16)
        behavior_tab = ttk.Frame(notebook, padding=16)
        notebook.add(avatar_tab, text="形象")
        notebook.add(voice_tab, text="语音与通知")
        notebook.add(refinement_tab, text="简报优化")
        notebook.add(behavior_tab, text="行为与归档")
        self._build_avatar_tab(avatar_tab)
        self._build_voice_tab(voice_tab)
        self._build_refinement_tab(refinement_tab)
        self._build_behavior_tab(behavior_tab)

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(12, 0))
        ttk.Button(footer, text="打开数据目录", command=self.open_data_dir).pack(side="left")
        ttk.Button(footer, text="查看 JSON", command=self.open_json).pack(side="left", padx=8)
        ttk.Button(footer, text="取消", command=self.root.destroy).pack(side="right")
        ttk.Button(footer, text="保存并应用", command=self.save).pack(side="right", padx=8)

    def _build_avatar_tab(self, frame: ttk.Frame) -> None:
        left = ttk.LabelFrame(frame, text="桌面形象", padding=14)
        left.pack(side="left", fill="both", expand=True, padx=(0, 8))
        right = ttk.LabelFrame(frame, text="测试", padding=14)
        right.pack(side="right", fill="y", padx=(8, 0))

        ttk.Checkbutton(left, text="启用桌面形象", variable=self._var("avatar.enabled", "bool")).grid(row=0, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Checkbutton(left, text="工作期间显示状态", variable=self._var("avatar.show_during_work", "bool")).grid(row=1, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Checkbutton(left, text="始终置顶", variable=self._var("avatar.always_on_top", "bool")).grid(row=2, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Checkbutton(left, text="空闲后自动隐藏", variable=self._var("avatar.hide_when_idle", "bool")).grid(row=3, column=0, columnspan=2, sticky="w", pady=4)
        ttk.Checkbutton(left, text="显示字幕气泡", variable=self._var("avatar.bubble_enabled", "bool")).grid(row=4, column=0, columnspan=2, sticky="w", pady=4)

        ttk.Label(left, text="内置主题").grid(row=5, column=0, sticky="w", pady=(14, 5))
        self.theme_combo = ttk.Combobox(left, state="readonly", values=list(THEME_LABELS), textvariable=self._var("avatar.theme"), width=18)
        self.theme_combo.grid(row=5, column=1, sticky="ew", pady=(14, 5))

        ttk.Label(left, text="显示位置").grid(row=6, column=0, sticky="w", pady=5)
        ttk.Combobox(left, state="readonly", values=list(POSITION_LABELS), textvariable=self._var("avatar.position"), width=18).grid(row=6, column=1, sticky="ew", pady=5)

        ttk.Label(left, text="缩放").grid(row=7, column=0, sticky="w", pady=5)
        ttk.Scale(left, from_=0.65, to=1.6, variable=self._var("avatar.scale", "double"), orient="horizontal").grid(row=7, column=1, sticky="ew", pady=5)

        ttk.Label(left, text="透明度").grid(row=8, column=0, sticky="w", pady=5)
        ttk.Scale(left, from_=0.45, to=1.0, variable=self._var("avatar.opacity", "double"), orient="horizontal").grid(row=8, column=1, sticky="ew", pady=5)

        ttk.Separator(left).grid(row=9, column=0, columnspan=2, sticky="ew", pady=14)
        ttk.Label(left, text="自定义角色包").grid(row=10, column=0, sticky="w", pady=5)
        self.pack_combo = ttk.Combobox(left, state="readonly", textvariable=self._var("avatar.pack_label"), width=24)
        self.pack_combo.grid(row=10, column=1, sticky="ew", pady=5)
        button_row = ttk.Frame(left)
        button_row.grid(row=11, column=0, columnspan=2, sticky="ew", pady=6)
        ttk.Button(button_row, text="导入 ZIP 角色包", command=self.import_pack).pack(side="left")
        ttk.Button(button_row, text="恢复内置角色", command=self.use_builtin).pack(side="left", padx=8)
        ttk.Label(left, text="角色包支持 PNG / GIF；至少包含 idle 状态。", foreground="#666666").grid(row=12, column=0, columnspan=2, sticky="w", pady=(8, 0))
        left.columnconfigure(1, weight=1)

        preview = tk.Canvas(right, width=190, height=240, bg="#F4F3FA", highlightthickness=0)
        preview.pack(pady=(4, 12))
        preview.create_oval(44, 184, 146, 205, fill="#D7D3EB", outline="")
        preview.create_rectangle(55, 75, 135, 170, fill="#6757E6", outline="#4636B7", width=4)
        preview.create_rectangle(67, 92, 123, 142, fill="#201A4D", outline="")
        preview.create_oval(78, 108, 90, 123, fill="#62D9FF", outline="")
        preview.create_oval(100, 108, 112, 123, fill="#62D9FF", outline="")
        preview.create_line(84, 133, 106, 133, fill="#62D9FF", width=3)
        preview.create_line(95, 75, 95, 54, fill="#4636B7", width=4)
        preview.create_oval(88, 43, 102, 57, fill="#FFE66D", outline="#4636B7")
        ttk.Button(right, text="启动 / 显示角色", command=lambda: self.test_state("idle")).pack(fill="x", pady=3)
        ttk.Button(right, text="思考状态", command=lambda: self.test_state("thinking")).pack(fill="x", pady=3)
        ttk.Button(right, text="工作状态", command=lambda: self.test_state("working")).pack(fill="x", pady=3)
        ttk.Button(right, text="测试状态", command=lambda: self.test_state("testing")).pack(fill="x", pady=3)
        ttk.Button(right, text="完成状态", command=lambda: self.test_state("success")).pack(fill="x", pady=3)
        ttk.Button(right, text="失败状态", command=lambda: self.test_state("failed")).pack(fill="x", pady=3)

    def _build_voice_tab(self, frame: ttk.Frame) -> None:
        box = ttk.LabelFrame(frame, text="语音播报", padding=16)
        box.pack(fill="x", pady=(0, 12))
        ttk.Checkbutton(box, text="任务结束后语音播报", variable=self._var("speech.enabled", "bool")).grid(row=0, column=0, columnspan=2, sticky="w", pady=5)
        ttk.Label(box, text="语音引擎").grid(row=1, column=0, sticky="w", pady=5)
        ttk.Combobox(box, state="readonly", values=list(SPEECH_ENGINE_LABELS), textvariable=self._var("speech.engine"), width=28).grid(row=1, column=1, sticky="ew", pady=5)
        ttk.Label(box, text="Edge 音色").grid(row=2, column=0, sticky="w", pady=5)
        ttk.Entry(box, textvariable=self._var("speech.edge_voice"), width=32).grid(row=2, column=1, sticky="ew", pady=5)
        ttk.Label(box, text="Edge 音高（Hz）").grid(row=3, column=0, sticky="w", pady=5)
        ttk.Spinbox(box, from_=-50, to=50, textvariable=self._var("speech.edge_pitch_hz", "int"), width=8).grid(row=3, column=1, sticky="w", pady=5)
        ttk.Label(box, text="SAPI 音色名称包含").grid(row=4, column=0, sticky="w", pady=5)
        ttk.Entry(box, textvariable=self._var("speech.voice_contains"), width=32).grid(row=4, column=1, sticky="ew", pady=5)
        ttk.Label(box, text="Edge 失败时使用；留空选择系统默认中文音色", foreground="#666666").grid(row=5, column=1, sticky="w")
        ttk.Label(box, text="语速（-10 到 10）").grid(row=6, column=0, sticky="w", pady=8)
        ttk.Spinbox(box, from_=-10, to=10, textvariable=self._var("speech.rate", "int"), width=8).grid(row=6, column=1, sticky="w", pady=8)
        ttk.Label(box, text="音量（0 到 100）").grid(row=7, column=0, sticky="w", pady=8)
        ttk.Spinbox(box, from_=0, to=100, textvariable=self._var("speech.volume", "int"), width=8).grid(row=7, column=1, sticky="w", pady=8)
        box.columnconfigure(1, weight=1)

        notify = ttk.LabelFrame(frame, text="桌面通知", padding=16)
        notify.pack(fill="x", pady=(0, 12))
        ttk.Checkbutton(notify, text="显示系统通知", variable=self._var("notification.enabled", "bool")).pack(anchor="w")

        quiet = ttk.LabelFrame(frame, text="静音时段", padding=16)
        quiet.pack(fill="x")
        ttk.Checkbutton(quiet, text="启用静音时段", variable=self._var("quiet.enabled", "bool")).grid(row=0, column=0, columnspan=4, sticky="w", pady=5)
        ttk.Label(quiet, text="开始").grid(row=1, column=0, sticky="w")
        ttk.Entry(quiet, textvariable=self._var("quiet.start"), width=8).grid(row=1, column=1, sticky="w", padx=(5, 18))
        ttk.Label(quiet, text="结束").grid(row=1, column=2, sticky="w")
        ttk.Entry(quiet, textvariable=self._var("quiet.end"), width=8).grid(row=1, column=3, sticky="w", padx=5)
        ttk.Checkbutton(quiet, text="静音时段仍允许桌面通知", variable=self._var("quiet.allow_notifications", "bool")).grid(row=2, column=0, columnspan=4, sticky="w", pady=8)
        ttk.Button(frame, text="测试语音与通知", command=self.test_voice).pack(anchor="w", pady=14)

    def _build_refinement_tab(self, frame: ttk.Frame) -> None:
        box = ttk.LabelFrame(frame, text="云端小模型整理（可选）", padding=16)
        box.pack(fill="x", pady=(0, 12))
        ttk.Checkbutton(
            box,
            text="启用播报内容智能精简",
            variable=self._var("refinement.enabled", "bool"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=5)
        ttk.Label(box, text="API Base URL").grid(row=1, column=0, sticky="w", pady=6)
        ttk.Entry(box, textvariable=self._var("refinement.base_url"), width=46).grid(row=1, column=1, sticky="ew", pady=6)
        ttk.Label(box, text="模型名称").grid(row=2, column=0, sticky="w", pady=6)
        ttk.Entry(box, textvariable=self._var("refinement.model"), width=32).grid(row=2, column=1, sticky="ew", pady=6)
        ttk.Label(box, text="API Key 环境变量").grid(row=3, column=0, sticky="w", pady=6)
        ttk.Entry(box, textvariable=self._var("refinement.api_key_env"), width=32).grid(row=3, column=1, sticky="ew", pady=6)
        ttk.Label(box, text="超时（秒）").grid(row=4, column=0, sticky="w", pady=6)
        ttk.Spinbox(box, from_=1, to=30, textvariable=self._var("refinement.timeout_seconds", "int"), width=8).grid(row=4, column=1, sticky="w", pady=6)
        ttk.Label(box, text="候选事实最大字符数").grid(row=5, column=0, sticky="w", pady=6)
        ttk.Spinbox(box, from_=400, to=2000, increment=100, textvariable=self._var("refinement.candidate_max_chars", "int"), width=10).grid(row=5, column=1, sticky="w", pady=6)
        ttk.Label(box, text="播报目标字符数").grid(row=6, column=0, sticky="w", pady=6)
        length_row = ttk.Frame(box)
        length_row.grid(row=6, column=1, sticky="w", pady=6)
        ttk.Spinbox(length_row, from_=20, to=300, textvariable=self._var("refinement.speech_min_chars", "int"), width=7).pack(side="left")
        ttk.Label(length_row, text=" 到 ").pack(side="left")
        ttk.Spinbox(length_row, from_=20, to=300, textvariable=self._var("refinement.speech_max_chars", "int"), width=7).pack(side="left")
        ttk.Checkbutton(
            box,
            text="缓存相同任务的有效整理结果",
            variable=self._var("refinement.cache_enabled", "bool"),
        ).grid(row=7, column=0, columnspan=2, sticky="w", pady=7)
        box.columnconfigure(1, weight=1)

        note = ttk.LabelFrame(frame, text="安全与降级", padding=16)
        note.pack(fill="x")
        ttk.Label(
            note,
            text=(
                "API Key 不会写入配置文件，只读取上方指定的环境变量。\n"
                "候选事实默认限制为 2,000 字符；模型只能返回 speech 和 fact_ids。\n"
                "缺少配置、断网、超时或校验失败时，会立即使用本地规则播报。"
            ),
            foreground="#555555",
            justify="left",
        ).pack(anchor="w")

    def _build_behavior_tab(self, frame: ttk.Frame) -> None:
        box = ttk.LabelFrame(frame, text="任务触发", padding=16)
        box.pack(fill="x", pady=(0, 12))
        ttk.Checkbutton(
            box,
            text="启用 Codex Voice Brief 助手（总开关）",
            variable=self._var("enabled", "bool"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=5)
        ttk.Label(box, text="最短任务时长（秒）").grid(row=1, column=0, sticky="w", pady=7)
        ttk.Spinbox(box, from_=0, to=3600, textvariable=self._var("minimum_task_seconds", "int"), width=10).grid(row=1, column=1, sticky="w", pady=7)
        ttk.Label(box, text="语音最大字符数").grid(row=2, column=0, sticky="w", pady=7)
        ttk.Spinbox(box, from_=80, to=1000, textvariable=self._var("max_speech_chars", "int"), width=10).grid(row=2, column=1, sticky="w", pady=7)
        ttk.Label(box, text="结果停留时间（秒）").grid(row=3, column=0, sticky="w", pady=7)
        ttk.Spinbox(box, from_=3, to=300, textvariable=self._var("avatar.result_display_seconds", "int"), width=10).grid(row=3, column=1, sticky="w", pady=7)
        ttk.Label(box, text="双击助手").grid(row=4, column=0, sticky="w", pady=7)
        ttk.Combobox(
            box,
            state="readonly",
            values=list(DOUBLE_CLICK_ACTION_LABELS),
            textvariable=self._var("avatar.double_click_action"),
            width=28,
        ).grid(row=4, column=1, sticky="w", pady=7)
        ttk.Label(box, text="Codex 听写快捷键").grid(row=5, column=0, sticky="w", pady=7)
        ttk.Entry(box, textvariable=self._var("avatar.dictation_hotkey"), width=30).grid(row=5, column=1, sticky="ew", pady=7)
        ttk.Label(box, text="需与 Codex 设置 → Voice → Toggle dictation hotkey 一致", foreground="#666666").grid(
            row=6, column=0, columnspan=2, sticky="w", pady=(0, 7)
        )
        box.columnconfigure(1, weight=1)

        archive = ttk.LabelFrame(frame, text="简报归档", padding=16)
        archive.pack(fill="x")
        ttk.Checkbutton(archive, text="保存 Markdown 与 JSON 简报", variable=self._var("archive.enabled", "bool")).pack(anchor="w", pady=5)
        ttk.Checkbutton(archive, text="在 Markdown 中附带 Codex 原始最终回复", variable=self._var("archive.include_raw", "bool")).pack(anchor="w", pady=5)
        ttk.Label(archive, text=str(user_home() / "briefs"), foreground="#666666").pack(anchor="w", pady=(9, 0))

    def _get(self, path: str, default: Any = None) -> Any:
        value: Any = self.config
        for key in path.split("."):
            if not isinstance(value, dict):
                return default
            value = value.get(key, default)
        return value

    def _load_values(self) -> None:
        mapping = {
            "enabled": self._get("enabled", True),
            "minimum_task_seconds": self._get("minimum_task_seconds", 8),
            "max_speech_chars": self._get("max_speech_chars", 260),
            "avatar.enabled": self._get("avatar.enabled", True),
            "avatar.show_during_work": self._get("avatar.show_during_work", True),
            "avatar.always_on_top": self._get("avatar.always_on_top", True),
            "avatar.hide_when_idle": self._get("avatar.hide_when_idle", False),
            "avatar.bubble_enabled": self._get("avatar.bubble_enabled", True),
            "avatar.scale": self._get("avatar.scale", 1.0),
            "avatar.opacity": self._get("avatar.opacity", 0.96),
            "avatar.result_display_seconds": self._get("avatar.result_display_seconds", 22),
            "avatar.dictation_hotkey": self._get("avatar.dictation_hotkey", "ctrl+alt+f9"),
            "speech.enabled": self._get("speech.enabled", True),
            "speech.edge_voice": self._get("speech.edge_voice", "zh-CN-XiaoxiaoNeural"),
            "speech.edge_pitch_hz": self._get("speech.edge_pitch_hz", 2),
            "speech.voice_contains": self._get("speech.voice_contains", ""),
            "speech.rate": self._get("speech.rate", 1),
            "speech.volume": self._get("speech.volume", 100),
            "refinement.enabled": self._get("speech_refinement.enabled", False),
            "refinement.base_url": self._get("speech_refinement.base_url", ""),
            "refinement.model": self._get("speech_refinement.model", ""),
            "refinement.api_key_env": self._get("speech_refinement.api_key_env", "CODEX_VOICE_BRIEF_API_KEY"),
            "refinement.timeout_seconds": self._get("speech_refinement.timeout_seconds", 5),
            "refinement.candidate_max_chars": self._get("speech_refinement.candidate_max_chars", 2000),
            "refinement.speech_min_chars": self._get("speech_refinement.speech_min_chars", 60),
            "refinement.speech_max_chars": self._get("speech_refinement.speech_max_chars", 120),
            "refinement.cache_enabled": self._get("speech_refinement.cache_enabled", True),
            "notification.enabled": self._get("notification.enabled", True),
            "quiet.enabled": self._get("quiet_hours.enabled", False),
            "quiet.start": self._get("quiet_hours.start", "23:00"),
            "quiet.end": self._get("quiet_hours.end", "08:00"),
            "quiet.allow_notifications": self._get("quiet_hours.allow_notifications", True),
            "archive.enabled": self._get("archive.enabled", True),
            "archive.include_raw": self._get("archive.include_raw_message", False),
        }
        theme_code = str(self._get("avatar.theme", "orbit"))
        mapping["avatar.theme"] = next((label for label, code in THEME_LABELS.items() if code == theme_code), "轨道紫")
        position_code = str(self._get("avatar.position", "bottom-right"))
        mapping["avatar.position"] = next((label for label, code in POSITION_LABELS.items() if code == position_code), "右下角")
        engine_code = str(self._get("speech.engine", "edge"))
        mapping["speech.engine"] = next((label for label, code in SPEECH_ENGINE_LABELS.items() if code == engine_code), "Edge Neural（推荐）")
        action_code = str(self._get("avatar.double_click_action", "disabled"))
        mapping["avatar.double_click_action"] = next(
            (label for label, code in DOUBLE_CLICK_ACTION_LABELS.items() if code == action_code),
            "启动/停止 Codex 听写",
        )
        for name, value in mapping.items():
            self.vars[name].set(value)
        self.refresh_packs()
        custom = str(self._get("avatar.custom_pack", ""))
        if str(self._get("avatar.mode", "builtin")) == "custom" and custom:
            label = next((label for label, slug in self.pack_map.items() if slug == custom), "")
            self.vars["avatar.pack_label"].set(label)
        else:
            self.vars["avatar.pack_label"].set("使用内置角色")

    def refresh_packs(self) -> None:
        self.pack_map = {"使用内置角色": ""}
        for slug, display_name in list_avatar_packs():
            self.pack_map[f"{display_name}  [{slug}]"] = slug
        self.pack_combo.configure(values=list(self.pack_map))

    def _set_nested(self, path: str, value: Any) -> None:
        current = self.config
        parts = path.split(".")
        for key in parts[:-1]:
            child = current.get(key)
            if not isinstance(child, dict):
                child = {}
                current[key] = child
            current = child
        current[parts[-1]] = value

    def _collect(self) -> None:
        simple = ["enabled", "minimum_task_seconds", "max_speech_chars"]
        for name in simple:
            self._set_nested(name, self.vars[name].get())
        field_map = {
            "avatar.enabled": "avatar.enabled",
            "avatar.show_during_work": "avatar.show_during_work",
            "avatar.always_on_top": "avatar.always_on_top",
            "avatar.hide_when_idle": "avatar.hide_when_idle",
            "avatar.bubble_enabled": "avatar.bubble_enabled",
            "avatar.scale": "avatar.scale",
            "avatar.opacity": "avatar.opacity",
            "avatar.result_display_seconds": "avatar.result_display_seconds",
            "avatar.dictation_hotkey": "avatar.dictation_hotkey",
            "speech.enabled": "speech.enabled",
            "speech.edge_voice": "speech.edge_voice",
            "speech.edge_pitch_hz": "speech.edge_pitch_hz",
            "speech.voice_contains": "speech.voice_contains",
            "speech.rate": "speech.rate",
            "speech.volume": "speech.volume",
            "refinement.enabled": "speech_refinement.enabled",
            "refinement.base_url": "speech_refinement.base_url",
            "refinement.model": "speech_refinement.model",
            "refinement.api_key_env": "speech_refinement.api_key_env",
            "refinement.timeout_seconds": "speech_refinement.timeout_seconds",
            "refinement.candidate_max_chars": "speech_refinement.candidate_max_chars",
            "refinement.speech_min_chars": "speech_refinement.speech_min_chars",
            "refinement.speech_max_chars": "speech_refinement.speech_max_chars",
            "refinement.cache_enabled": "speech_refinement.cache_enabled",
            "notification.enabled": "notification.enabled",
            "quiet.enabled": "quiet_hours.enabled",
            "quiet.start": "quiet_hours.start",
            "quiet.end": "quiet_hours.end",
            "quiet.allow_notifications": "quiet_hours.allow_notifications",
            "archive.enabled": "archive.enabled",
            "archive.include_raw": "archive.include_raw_message",
        }
        for variable_name, config_name in field_map.items():
            self._set_nested(config_name, self.vars[variable_name].get())
        self._set_nested("avatar.theme", THEME_LABELS.get(str(self.vars["avatar.theme"].get()), "orbit"))
        self._set_nested("avatar.position", POSITION_LABELS.get(str(self.vars["avatar.position"].get()), "bottom-right"))
        self._set_nested("speech.engine", SPEECH_ENGINE_LABELS.get(str(self.vars["speech.engine"].get()), "edge"))
        self._set_nested(
            "avatar.double_click_action",
            DOUBLE_CLICK_ACTION_LABELS.get(str(self.vars["avatar.double_click_action"].get()), "disabled"),
        )
        pack_label = str(self.vars["avatar.pack_label"].get())
        slug = self.pack_map.get(pack_label, "")
        self._set_nested("avatar.custom_pack", slug)
        self._set_nested("avatar.mode", "custom" if slug else "builtin")

    def save(self) -> None:
        try:
            self._collect()
            atomic_write_json(config_path(), self.config)
            if self.config.get("enabled", True):
                ensure_avatar_running(self.config)
                write_avatar_state("idle", title="设置已应用", text="新的助手设置已经生效。", duration_seconds=8)
            else:
                stop_avatar()
            messagebox.showinfo("Codex Voice Brief Avatar", "设置已保存并应用。")
        except Exception as exc:
            messagebox.showerror("保存失败", str(exc))

    def import_pack(self) -> None:
        filename = filedialog.askopenfilename(title="选择角色包", filetypes=[("ZIP 角色包", "*.zip"), ("所有文件", "*.*")])
        if not filename:
            return
        try:
            slug, _destination, manifest = import_avatar_zip(Path(filename))
            self.refresh_packs()
            label = next(label for label, value in self.pack_map.items() if value == slug)
            self.vars["avatar.pack_label"].set(label)
            messagebox.showinfo("导入完成", f"已导入角色：{manifest.get('display_name') or manifest.get('name')}")
        except Exception as exc:
            messagebox.showerror("角色包导入失败", str(exc))

    def use_builtin(self) -> None:
        self.vars["avatar.pack_label"].set("使用内置角色")

    def test_state(self, status: str) -> None:
        try:
            self._collect()
            atomic_write_json(config_path(), self.config)
            ensure_avatar_running(self.config)
            labels = {
                "idle": ("Codex 助手", "准备就绪。双击角色可以打开设置。"),
                "thinking": ("正在理解任务", "正在分析目标和约束。"),
                "working": ("正在修改", "正在读取文件并编写代码。"),
                "testing": ("正在测试", "正在运行自动化检查。"),
                "success": ("任务已完成", "简报、语音和形象状态均正常。"),
                "failed": ("任务仍有问题", "这是失败状态的预览。"),
            }
            title, text = labels[status]
            write_avatar_state(status, title=title, text=text, duration_seconds=16)
        except Exception as exc:
            messagebox.showerror("测试失败", str(exc))

    def test_voice(self) -> None:
        try:
            self._collect()
            preview_config = json.loads(json.dumps(self.config, ensure_ascii=False))
            threading.Thread(
                target=speak,
                args=("你好，这是当前语音设置的测试效果。", preview_config, plugin_root()),
                daemon=True,
            ).start()
        except Exception as exc:
            messagebox.showerror("测试失败", str(exc))

    def open_data_dir(self) -> None:
        path = user_home()
        path.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])

    def open_json(self) -> None:
        path = config_path()
        if not path.exists():
            atomic_write_json(path, self.config)
        if os.name == "nt":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])

    def run(self) -> None:
        self.root.mainloop()


def main() -> int:
    SettingsApp().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
