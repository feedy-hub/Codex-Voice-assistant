from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, Optional

from avatar_state import ensure_avatar_running, write_avatar_state
from brief import archive_brief, build_brief, speech_text
from fact_candidates import build_candidate_package
from runtime import (
    atomic_write_json,
    in_quiet_hours,
    load_config,
    log_error,
    plugin_root,
    queue_dir,
    state_dir,
    turn_state_path,
)


def output_for_event(event: str) -> None:
    if event in {"SessionStart", "UserPromptSubmit", "Stop", "SubagentStop"}:
        payload: Dict[str, Any] = {"continue": True}
    else:
        payload = {}
    sys.stdout.write(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    sys.stdout.flush()


def read_payload() -> Dict[str, Any]:
    raw = ""
    if len(sys.argv) >= 3 and sys.argv[1] == "--payload-file":
        payload_path = Path(sys.argv[2])
        try:
            raw = payload_path.read_text(encoding="utf-8-sig")
        finally:
            try:
                payload_path.unlink()
            except OSError:
                pass
    else:
        stream = getattr(sys.stdin, "buffer", None)
        if stream is not None:
            raw = stream.read().decode("utf-8", errors="replace")
        else:
            raw = sys.stdin.read()
    if not raw.strip():
        return {}
    # Codex tool payloads can contain literal control characters in captured
    # command output. Accept them so a malformed event cannot leave the avatar
    # permanently stuck in its previous working state.
    parsed = json.loads(raw, strict=False)
    return parsed if isinstance(parsed, dict) else {}


def record_start(payload: Dict[str, Any]) -> None:
    state = {
        "started_at": time.time(),
        "session_id": str(payload.get("session_id") or ""),
        "turn_id": str(payload.get("turn_id") or ""),
        "cwd": str(payload.get("cwd") or ""),
        "prompt_preview": str(payload.get("prompt") or "")[:500],
    }
    path = turn_state_path(state["session_id"], state["turn_id"])
    atomic_write_json(path, state)


def pop_start(payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    path = turn_state_path(str(payload.get("session_id") or ""), str(payload.get("turn_id") or ""))
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, dict) else None
    finally:
        try:
            path.unlink()
        except OSError:
            pass


def is_duplicate(message: str, cooldown_seconds: int) -> bool:
    digest = hashlib.sha256(message.encode("utf-8")).hexdigest()
    path = state_dir() / "last-stop.json"
    now = time.time()
    try:
        if path.exists():
            with path.open("r", encoding="utf-8") as fh:
                previous = json.load(fh)
            if previous.get("hash") == digest and now - float(previous.get("time", 0)) < cooldown_seconds:
                return True
    except Exception:
        pass
    atomic_write_json(path, {"hash": digest, "time": now})
    return False


def spawn_worker(job_path: Path) -> None:
    worker = plugin_root() / "scripts" / "worker.py"
    args = [sys.executable, str(worker), str(job_path)]
    if os.environ.get("CODEX_VOICE_BRIEF_SYNC") == "1":
        subprocess.run(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240, check=False)
        return
    kwargs: Dict[str, Any] = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if os.name == "nt":
        kwargs["creationflags"] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs["start_new_session"] = True
    subprocess.Popen(args, **kwargs)


def build_delivery_job(
    brief: Any,
    message: str,
    config: Dict[str, Any],
    *,
    should_speak: bool,
    should_notify: bool,
) -> Dict[str, Any]:
    refinement = config.get("speech_refinement", {})
    if not isinstance(refinement, dict):
        refinement = {}
    candidate_limit = int(refinement.get("candidate_max_chars", 2000))
    return {
        "title": brief.title,
        "notification_body": brief.summary[:240],
        "speech_text": speech_text(brief, int(config.get("max_speech_chars", 260))),
        "brief_status": brief.status,
        "source_hash": brief.source_hash,
        "candidate_facts": build_candidate_package(message, brief, max_chars=candidate_limit),
        "notify": should_notify,
        "speak": should_speak,
    }


def _safe_preview(value: str, limit: int = 90) -> str:
    value = re.sub(r"```[\s\S]*?```", " ", value or "")
    value = re.sub(r"(?:[A-Za-z]:\\|/)[^\s，。；]+", "相关文件", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


def _tool_action(payload: Dict[str, Any]) -> tuple[str, str]:
    tool_name = str(payload.get("tool_name") or "")
    tool_input = payload.get("tool_input")
    command = ""
    if isinstance(tool_input, dict):
        command = str(tool_input.get("command") or tool_input.get("description") or "")
    lower = (tool_name + " " + command).lower()
    if any(token in lower for token in ("pytest", "unittest", "npm test", "pnpm test", "yarn test", "cargo test", "go test", "build", "compile", "lint")):
        return "testing", "正在运行测试或构建检查。"
    if tool_name == "apply_patch" or any(token in lower for token in ("write", "edit", "patch")):
        return "working", "正在修改文件。"
    if any(token in lower for token in ("read", "cat ", "grep", "find", "search", "ls ", "dir ")):
        return "thinking", "正在读取和分析项目内容。"
    if tool_name.startswith("mcp__"):
        return "working", "正在调用项目工具。"
    if tool_name == "Bash":
        return "working", "正在执行开发命令。"
    return "working", "正在处理任务。"


def _response_text(value: Any, depth: int = 0) -> str:
    if depth > 4:
        return ""
    if isinstance(value, str):
        return value[:4000]
    if isinstance(value, dict):
        return " ".join(_response_text(item, depth + 1) for item in value.values())[:5000]
    if isinstance(value, list):
        return " ".join(_response_text(item, depth + 1) for item in value[:20])[:5000]
    return str(value)[:500]


def handle_session_start(payload: Dict[str, Any], config: Dict[str, Any]) -> None:
    avatar = config.get("avatar", {})
    if not avatar.get("enabled", True) or not avatar.get("launch_on_session", True):
        return
    ensure_avatar_running(config)
    source = str(payload.get("source") or "startup")
    text = "Codex 会话已恢复。" if source == "resume" else "Codex 助手已准备就绪。"
    write_avatar_state("idle", title="Codex 助手", text=text, duration_seconds=8, session_id=str(payload.get("session_id") or ""))


def handle_prompt(payload: Dict[str, Any], config: Dict[str, Any]) -> None:
    record_start(payload)
    avatar = config.get("avatar", {})
    if not avatar.get("enabled", True) or not avatar.get("show_during_work", True):
        return
    ensure_avatar_running(config)
    prompt = str(payload.get("prompt") or "")
    text = "正在理解任务目标和约束。"
    if avatar.get("show_task_preview", True) and prompt.strip():
        text = "正在处理：" + _safe_preview(prompt, 72)
    write_avatar_state(
        "thinking",
        title="收到新任务",
        text=text,
        session_id=str(payload.get("session_id") or ""),
        turn_id=str(payload.get("turn_id") or ""),
    )


def handle_pre_tool(payload: Dict[str, Any], config: Dict[str, Any]) -> None:
    avatar = config.get("avatar", {})
    if not avatar.get("enabled", True) or not avatar.get("show_during_work", True):
        return
    ensure_avatar_running(config)
    status, text = _tool_action(payload)
    write_avatar_state(
        status,
        title={"thinking": "正在分析", "testing": "正在测试"}.get(status, "正在处理"),
        text=text,
        session_id=str(payload.get("session_id") or ""),
        turn_id=str(payload.get("turn_id") or ""),
        tool_name=str(payload.get("tool_name") or ""),
    )


def handle_post_tool(payload: Dict[str, Any], config: Dict[str, Any]) -> None:
    avatar = config.get("avatar", {})
    if not avatar.get("enabled", True) or not avatar.get("show_during_work", True):
        return
    tool_status, _text = _tool_action(payload)
    if tool_status != "testing":
        return
    response = _response_text(payload.get("tool_response")).lower()
    failed = bool(re.search(r"\b(failed|failure|error|exception)\b|未通过|测试失败|构建失败|编译失败", response))
    if failed:
        write_avatar_state(
            "failed",
            title="测试发现问题",
            text="测试或构建返回了失败结果，Codex 正在继续检查。",
            duration_seconds=6,
            session_id=str(payload.get("session_id") or ""),
            turn_id=str(payload.get("turn_id") or ""),
            tool_name=str(payload.get("tool_name") or ""),
        )
    else:
        write_avatar_state(
            "working",
            title="测试结果已返回",
            text="正在整理测试结果并完成任务。",
            session_id=str(payload.get("session_id") or ""),
            turn_id=str(payload.get("turn_id") or ""),
            tool_name=str(payload.get("tool_name") or ""),
        )


def handle_stop(payload: Dict[str, Any], config: Dict[str, Any]) -> None:
    if not config.get("enabled", True):
        return
    if config.get("skip_when_stop_hook_active", True) and payload.get("stop_hook_active"):
        return

    message = str(payload.get("last_assistant_message") or "").strip()
    if len(message) < int(config.get("minimum_message_chars", 20)):
        return
    if is_duplicate(message, int(config.get("cooldown_seconds", 10))):
        return

    start = pop_start(payload)
    duration: Optional[float] = None
    if start and start.get("started_at"):
        duration = max(0.0, time.time() - float(start["started_at"]))

    brief = build_brief(
        message,
        duration_seconds=duration,
        cwd=str(payload.get("cwd") or ""),
        session_id=str(payload.get("session_id") or ""),
        turn_id=str(payload.get("turn_id") or ""),
    )

    archive = config.get("archive", {})
    if archive.get("enabled", True):
        archive_brief(brief, message, bool(archive.get("include_raw_message", False)))

    avatar = config.get("avatar", {})
    if avatar.get("enabled", True):
        ensure_avatar_running(config)
        avatar_status = {
            "success": "success",
            "failure": "failed",
            "partial": "failed",
            "unknown": "waiting",
        }.get(brief.status, "waiting")
        avatar_text = brief.summary
        if brief.risks:
            avatar_text += " 注意：" + "；".join(brief.risks[:1])
        write_avatar_state(
            avatar_status,
            title=brief.title,
            text=avatar_text,
            duration_seconds=float(avatar.get("result_display_seconds", 22)),
            session_id=brief.session_id,
            turn_id=brief.turn_id,
            metadata={"brief_status": brief.status, "duration_seconds": brief.duration_seconds},
        )

    forced = os.environ.get("CODEX_VOICE_BRIEF_FORCE") == "1"
    minimum = float(config.get("minimum_task_seconds", 8))
    duration_allows_delivery = forced or (
        (duration is not None and duration >= minimum)
        or (duration is None and config.get("speak_when_duration_unknown", True))
    )

    quiet = in_quiet_hours(config)
    quiet_config = config.get("quiet_hours", {})
    should_speak = duration_allows_delivery and bool(config.get("speech", {}).get("enabled", True)) and not quiet
    should_notify = duration_allows_delivery and bool(config.get("notification", {}).get("enabled", True)) and (
        not quiet or bool(quiet_config.get("allow_notifications", True))
    )
    if not should_speak and not should_notify:
        return

    job = build_delivery_job(
        brief,
        message,
        config,
        should_speak=should_speak,
        should_notify=should_notify,
    )
    queue_dir().mkdir(parents=True, exist_ok=True)
    job_path = queue_dir() / f"job-{int(time.time() * 1000)}-{brief.source_hash[:8]}.json"
    atomic_write_json(job_path, job)
    spawn_worker(job_path)


def main() -> int:
    event = ""
    try:
        payload = read_payload()
        event = str(payload.get("hook_event_name") or "")
        config = load_config()
        if not config.get("enabled", True):
            output_for_event(event)
            return 0
        if event == "SessionStart":
            handle_session_start(payload, config)
        elif event == "UserPromptSubmit":
            handle_prompt(payload, config)
        elif event == "PreToolUse":
            handle_pre_tool(payload, config)
        elif event == "PostToolUse":
            handle_post_tool(payload, config)
        elif event == "Stop":
            handle_stop(payload, config)
        output_for_event(event)
        return 0
    except Exception as exc:
        log_error("hook", exc)
        output_for_event(event)
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
