from __future__ import annotations

import platform
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict


def notify(title: str, body: str, config: Dict[str, Any], plugin_root: Path) -> bool:
    section = config.get("notification", {})
    if not section.get("enabled", True):
        return True
    duration = int(section.get("duration_seconds", 4))
    system = platform.system().lower()

    try:
        if system == "windows":
            powershell = shutil.which("powershell.exe") or shutil.which("powershell")
            if not powershell:
                return False
            script = plugin_root / "scripts" / "windows_notify.ps1"
            payload = title.replace("\n", " ") + "\n" + body.replace("\n", " ")
            completed = subprocess.run(
                [powershell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script),
                 "-DurationSeconds", str(max(1, min(15, duration)))],
                input=payload,
                text=True,
                encoding="utf-8",
                errors="replace",
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=30,
            )
            return completed.returncode == 0

        if system == "darwin" and shutil.which("osascript"):
            safe_title = title.replace('"', '\\"')
            safe_body = body.replace('"', '\\"')
            script_text = f'display notification "{safe_body}" with title "{safe_title}"'
            return subprocess.run(["osascript", "-e", script_text], timeout=15).returncode == 0

        if shutil.which("notify-send"):
            return subprocess.run(["notify-send", title, body], timeout=15).returncode == 0
    except Exception:
        return False
    return False
