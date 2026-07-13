from __future__ import annotations

import json
import os
import re
import tempfile
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional


def plugin_root() -> Path:
    return Path(__file__).resolve().parents[1]


def user_home() -> Path:
    custom = os.environ.get("CODEX_VOICE_BRIEF_HOME")
    return Path(custom).expanduser() if custom else Path.home() / ".codex-voice-brief"


def plugin_data_dir() -> Path:
    value = os.environ.get("PLUGIN_DATA") or os.environ.get("CLAUDE_PLUGIN_DATA")
    return Path(value).expanduser() if value else user_home() / "runtime"


def ensure_dirs() -> None:
    for path in (user_home(), plugin_data_dir(), state_dir(), queue_dir(), log_dir()):
        path.mkdir(parents=True, exist_ok=True)


def state_dir() -> Path:
    return plugin_data_dir() / "state"


def queue_dir() -> Path:
    return user_home() / "queue"


def log_dir() -> Path:
    return user_home() / "logs"


def default_config_path() -> Path:
    return plugin_root() / "config" / "default.json"


def config_path() -> Path:
    explicit = os.environ.get("CODEX_VOICE_BRIEF_CONFIG")
    return Path(explicit).expanduser() if explicit else user_home() / "config.json"


def _deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    result = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load_config() -> Dict[str, Any]:
    ensure_dirs()
    with default_config_path().open("r", encoding="utf-8") as fh:
        default = json.load(fh)

    path = config_path()
    if not path.exists():
        atomic_write_json(path, default)
        return default

    try:
        with path.open("r", encoding="utf-8-sig") as fh:
            override = json.load(fh)
        return _deep_merge(default, override)
    except Exception as exc:
        log_error("config", exc)
        return default


def atomic_write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def atomic_write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def safe_id(value: Optional[str]) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", value or "unknown")
    return cleaned[:120] or "unknown"


def turn_state_path(session_id: Optional[str], turn_id: Optional[str]) -> Path:
    return state_dir() / f"turn-{safe_id(session_id)}-{safe_id(turn_id)}.json"


def log_error(component: str, exc: BaseException) -> None:
    try:
        ensure_dirs()
        stamp = datetime.now().isoformat(timespec="seconds")
        with (log_dir() / "errors.log").open("a", encoding="utf-8") as fh:
            fh.write(f"[{stamp}] {component}: {type(exc).__name__}: {exc}\n")
    except Exception:
        pass


def parse_hhmm(value: str) -> int:
    hours, minutes = value.split(":", 1)
    return int(hours) * 60 + int(minutes)


def in_quiet_hours(config: Dict[str, Any], now: Optional[datetime] = None) -> bool:
    if os.environ.get("CODEX_VOICE_BRIEF_IGNORE_QUIET") == "1":
        return False
    quiet = config.get("quiet_hours", {})
    if not quiet.get("enabled", False):
        return False
    try:
        current = now or datetime.now()
        minute = current.hour * 60 + current.minute
        start = parse_hhmm(str(quiet.get("start", "23:00")))
        end = parse_hhmm(str(quiet.get("end", "08:00")))
        if start == end:
            return True
        if start < end:
            return start <= minute < end
        return minute >= start or minute < end
    except Exception:
        return False


def avatar_state_path() -> Path:
    return user_home() / "avatar-state.json"


def avatar_pid_path() -> Path:
    return user_home() / "avatar.pid"


def avatar_launch_lock_path() -> Path:
    return user_home() / "avatar-launch.lock"


def avatar_packs_dir() -> Path:
    path = user_home() / "avatars"
    path.mkdir(parents=True, exist_ok=True)
    return path
