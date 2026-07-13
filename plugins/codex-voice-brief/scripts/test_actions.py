from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

from avatar_state import ensure_avatar_running, write_avatar_state
from runtime import atomic_write_json, load_config, plugin_root, queue_dir


def test_voice() -> int:
    config = load_config()
    queue_dir().mkdir(parents=True, exist_ok=True)
    job = {
        "title": "Codex Voice Brief Avatar",
        "notification_body": "语音、通知和角色测试成功。",
        "speech_text": "Codex语音简报测试成功。桌面角色已经准备就绪。",
        "notify": bool(config.get("notification", {}).get("enabled", True)),
        "speak": True,
    }
    path = queue_dir() / f"manual-test-{int(time.time() * 1000)}.json"
    atomic_write_json(path, job)
    worker = plugin_root() / "scripts" / "worker.py"
    return subprocess.call([sys.executable, str(worker), str(path)])


def test_avatar(status: str = "success") -> int:
    config = load_config()
    ensure_avatar_running(config)
    labels = {
        "idle": ("Codex 助手", "准备就绪"),
        "thinking": ("正在理解任务", "我正在分析你的要求。"),
        "working": ("正在处理", "正在读取文件并修改代码。"),
        "testing": ("正在测试", "正在运行自动化检查。"),
        "success": ("任务已完成", "桌面角色、简报与语音功能测试成功。"),
        "failed": ("任务仍有问题", "这是失败状态的显示测试。"),
        "waiting": ("需要你的决定", "Codex 正在等待下一步指令。"),
    }
    title, text = labels.get(status, labels["working"])
    write_avatar_state(status, title=title, text=text, duration_seconds=20)
    return 0


def cycle() -> int:
    config = load_config()
    ensure_avatar_running(config)
    sequence = ["thinking", "working", "testing", "success"]
    for status in sequence:
        test_avatar(status)
        time.sleep(1.7)
    return 0


def main() -> int:
    action = sys.argv[1] if len(sys.argv) > 1 else "all"
    if action == "voice":
        return test_voice()
    if action == "cycle":
        return cycle()
    if action == "all":
        test_avatar("success")
        return test_voice()
    return test_avatar(action)


if __name__ == "__main__":
    raise SystemExit(main())
