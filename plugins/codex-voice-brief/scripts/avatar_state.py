from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional

from runtime import (
    atomic_write_json,
    avatar_launch_lock_path,
    avatar_pid_path,
    avatar_state_path,
    load_config,
    log_error,
    plugin_root,
    user_home,
)

VALID_STATES = {"idle", "thinking", "working", "testing", "success", "failed", "waiting", "hidden", "__exit__"}


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def read_avatar_state() -> Dict[str, Any]:
    path = avatar_state_path()
    try:
        with path.open("r", encoding="utf-8-sig") as fh:
            value = json.load(fh)
        return value if isinstance(value, dict) else {}
    except Exception:
        return {}


def write_avatar_state(
    status: str,
    *,
    title: str = "Codex 助手",
    text: str = "",
    duration_seconds: Optional[float] = None,
    session_id: str = "",
    turn_id: str = "",
    tool_name: str = "",
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    if status not in VALID_STATES:
        status = "working"
    now = time.time()
    expires_at = now + duration_seconds if duration_seconds and duration_seconds > 0 else None
    payload: Dict[str, Any] = {
        "status": status,
        "title": str(title or "Codex 助手")[:100],
        "text": str(text or "")[:1200],
        "updated_at": now,
        "updated_at_iso": _now_iso(),
        "expires_at": expires_at,
        "session_id": str(session_id or "")[:160],
        "turn_id": str(turn_id or "")[:160],
        "tool_name": str(tool_name or "")[:160],
    }
    if metadata:
        payload["metadata"] = metadata
    atomic_write_json(avatar_state_path(), payload)
    return payload


def _read_pid() -> Optional[int]:
    try:
        return int(avatar_pid_path().read_text(encoding="utf-8").strip())
    except Exception:
        return None


def process_alive(pid: Optional[int]) -> bool:
    if not pid or pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes

            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if handle:
                ctypes.windll.kernel32.CloseHandle(handle)
                return True
            return False
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def avatar_is_running() -> bool:
    return process_alive(_read_pid())


def _acquire_launch_lock() -> bool:
    lock = avatar_launch_lock_path()
    try:
        if lock.exists() and time.time() - lock.stat().st_mtime > 15:
            lock.unlink(missing_ok=True)
        fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(str(os.getpid()))
        return True
    except FileExistsError:
        return False
    except Exception:
        return True


def _release_launch_lock() -> None:
    try:
        avatar_launch_lock_path().unlink(missing_ok=True)
    except Exception:
        pass


def _gui_python() -> str:
    executable = Path(sys.executable)
    if os.name == "nt" and executable.name.lower() == "python.exe":
        pythonw = executable.with_name("pythonw.exe")
        if pythonw.exists():
            return str(pythonw)
    return str(executable)


def ensure_avatar_running(config: Optional[Dict[str, Any]] = None) -> bool:
    config = config or load_config()
    avatar = config.get("avatar", {})
    if not config.get("enabled", True) or not avatar.get("enabled", True):
        return False
    if avatar_is_running():
        return True
    if not _acquire_launch_lock():
        return False
    try:
        script = plugin_root() / "scripts" / "avatar_app.py"
        env = os.environ.copy()
        env.setdefault("CODEX_VOICE_BRIEF_HOME", str(user_home()))
        kwargs: Dict[str, Any] = {
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
            "cwd": str(plugin_root()),
            "env": env,
            "close_fds": True,
        }
        if os.name == "nt":
            kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            kwargs["start_new_session"] = True
        subprocess.Popen([_gui_python(), str(script)], **kwargs)
        # The avatar process removes the launch lock after claiming the PID.
        # A stale lock expires automatically, preventing duplicate launches from rapid hooks.
        return True
    except Exception as exc:
        _release_launch_lock()
        log_error("avatar-launch", exc)
        return False


def _clear_avatar_runtime_files() -> None:
    for path in (avatar_pid_path(), avatar_launch_lock_path()):
        try:
            path.unlink(missing_ok=True)
        except Exception:
            pass


def stop_avatar(timeout_seconds: float = 1.5, poll_interval: float = 0.05) -> bool:
    pid = _read_pid()
    if not process_alive(pid):
        _clear_avatar_runtime_files()
        return True

    request_avatar_exit()
    deadline = time.monotonic() + max(0.0, timeout_seconds)
    while time.monotonic() < deadline:
        if not process_alive(pid):
            _clear_avatar_runtime_files()
            return True
        time.sleep(max(0.0, poll_interval))

    log_error("avatar-stop", RuntimeError(f"avatar process {pid} did not exit before timeout"))
    return False


def request_avatar_exit() -> None:
    write_avatar_state("__exit__", title="Codex 助手", text="")
