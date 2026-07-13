from __future__ import annotations

import hashlib
import html
import re
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

from runtime import atomic_write_json, atomic_write_text, user_home


@dataclass
class Brief:
    status: str
    title: str
    summary: str
    changes: List[str]
    test_status: str
    risks: List[str]
    next_action: str
    duration_seconds: Optional[float]
    cwd: str
    session_id: str
    turn_id: str
    created_at: str
    source_hash: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


SUCCESS_WORDS = ("完成", "成功", "通过", "已修复", "已实现", "done", "success", "passed", "fixed", "implemented")
FAIL_WORDS = ("失败", "未通过", "报错", "错误", "无法", "阻塞", "failed", "error", "exception", "blocked")
ACTION_WORDS = ("新增", "修改", "修复", "更新", "删除", "重构", "实现", "补充", "生成", "创建", "完成", "added", "changed", "fixed", "updated", "removed", "refactor")
TEST_WORDS = ("测试", "test", "pytest", "unittest", "检查", "lint", "build", "编译", "通过", "passed", "failed")
RISK_WORDS = ("风险", "注意", "尚未", "未完成", "仍需", "限制", "问题", "warning", "risk", "remaining", "todo")
NEXT_WORDS = ("下一步", "建议", "后续", "接下来", "next", "recommend")


def _strip_code_blocks(text: str) -> str:
    return re.sub(r"```[\s\S]*?```", " ", text)


def clean_markdown(text: str) -> str:
    text = html.unescape(text or "")
    text = _strip_code_blocks(text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<https?://[^>]+>", " ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"[*_~]+", "", text)
    text = re.sub(r"^\s{0,3}#{1,6}\s*", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\s*>\s?", "", text, flags=re.MULTILINE)
    return text.replace("\r\n", "\n").replace("\r", "\n")


def candidate_lines(text: str) -> List[str]:
    cleaned = clean_markdown(text)
    result: List[str] = []
    for raw in cleaned.split("\n"):
        raw = re.sub(r"^\s*(?:[-+*]|\d+[.)]|[✅✔❌⚠️•])\s*", "", raw).strip()
        raw = re.sub(r"\s+", " ", raw)
        if not raw or set(raw) <= {"-", "=", "|", ":"}:
            continue
        chunks = re.split(r"(?<=[。！？!?；;])\s*", raw)
        for chunk in chunks:
            line = chunk.strip(" 。；;\t")
            if not line:
                continue
            if len(line) > 500:
                line = line[:500]
            result.append(line)
    return result


def _contains_any(text: str, words: Iterable[str]) -> bool:
    lower = text.lower()
    return any(word.lower() in lower for word in words)


def detect_status(text: str) -> str:
    lower = text.lower()
    explicit_failure = bool(re.search(
        r"未通过|测试失败|构建失败|编译失败|仍有(?:错误|问题)|\b(?:failed|failure|error|exception|blocked)\b",
        lower,
    ))
    completion = _contains_any(lower, (
        "已完成", "完成了", "已实现", "已修复", "已生成", "done", "implemented", "fixed", "created"
    ))
    explicit_success = bool(re.search(
        r"测试(?:全部|均)?通过|全部通过|构建成功|编译成功|\b(?:tests? passed|successfully completed)\b",
        lower,
    ))
    if explicit_failure and completion:
        return "partial"
    if explicit_failure:
        return "failure"
    if explicit_success or completion:
        return "success"

    fail_hits = sum(lower.count(word.lower()) for word in FAIL_WORDS)
    success_hits = sum(lower.count(word.lower()) for word in SUCCESS_WORDS)
    if fail_hits > success_hits:
        return "failure"
    if success_hits:
        return "success"
    return "unknown"


def _shorten(value: str, limit: int) -> str:
    value = re.sub(r"\s+", " ", value).strip(" -—:：。")
    if len(value) <= limit:
        return value
    return value[: max(1, limit - 1)].rstrip("，,；;。 ") + "…"


def _is_path_heavy(line: str) -> bool:
    pathish = len(re.findall(r"(?:[A-Za-z]:\\|/)[^\s,，;；]+", line))
    return pathish >= 2 or (pathish == 1 and len(line) > 120)


def _choose_title(lines: List[str], status: str) -> str:
    for line in lines:
        if _is_path_heavy(line):
            continue
        if 4 <= len(line) <= 80 and not _contains_any(line, ("下载", "sandbox:/")):
            return _shorten(line, 48)
    return {
        "success": "Codex 任务已完成",
        "failure": "Codex 任务仍有问题",
        "partial": "Codex 任务部分完成",
    }.get(status, "Codex 任务已结束")


def _unique(items: Iterable[str], limit: int, char_limit: int = 100) -> List[str]:
    seen = set()
    output = []
    for item in items:
        item = _shorten(item, char_limit)
        key = re.sub(r"\W+", "", item).lower()
        if not key or key in seen:
            continue
        seen.add(key)
        output.append(item)
        if len(output) >= limit:
            break
    return output


def _extract(lines: List[str], words: Iterable[str], limit: int) -> List[str]:
    return _unique((line for line in lines if _contains_any(line, words) and not _is_path_heavy(line)), limit)


def _summary_lines(lines: List[str]) -> List[str]:
    preferred = []
    fallback = []
    for line in lines:
        if _is_path_heavy(line) or len(line) < 6:
            continue
        if _contains_any(line, ACTION_WORDS) or _contains_any(line, SUCCESS_WORDS):
            preferred.append(line)
        elif not _contains_any(line, NEXT_WORDS + RISK_WORDS):
            fallback.append(line)
    return _unique(preferred + fallback, 3, 110)


def build_brief(
    message: str,
    *,
    duration_seconds: Optional[float],
    cwd: str,
    session_id: str,
    turn_id: str,
) -> Brief:
    lines = candidate_lines(message)
    status = detect_status(message)
    title = _choose_title(lines, status)
    changes = _extract(lines, ACTION_WORDS, 5)
    tests = _extract(lines, TEST_WORDS, 2)
    risks = _extract(lines, RISK_WORDS, 3)
    next_items = _extract(lines, NEXT_WORDS, 1)
    summary_items = _summary_lines(lines)

    summary = "；".join(summary_items) if summary_items else title
    summary = _shorten(summary, 220)
    test_status = "；".join(tests) if tests else "未在最终回复中识别到明确测试结论"
    next_action = next_items[0] if next_items else ""
    digest = hashlib.sha256((message or "").encode("utf-8")).hexdigest()

    return Brief(
        status=status,
        title=title,
        summary=summary,
        changes=changes,
        test_status=_shorten(test_status, 180),
        risks=risks,
        next_action=_shorten(next_action, 140),
        duration_seconds=round(duration_seconds, 2) if duration_seconds is not None else None,
        cwd=cwd,
        session_id=session_id,
        turn_id=turn_id,
        created_at=datetime.now().astimezone().isoformat(timespec="seconds"),
        source_hash=digest,
    )


def _speech_clause(value: str) -> str:
    value = re.sub(r"^(?:测试情况|需要注意|风险|注意|下一步|接下来)\s*[:：]\s*", "", value or "")
    value = re.sub(r"^已完成\s*", "", value)
    return re.sub(r"\s+", " ", value).strip(" ，,。；;:：")


def _speech_key(value: str) -> str:
    return re.sub(r"\W+", "", _speech_clause(value)).lower()


def _contains_clause(container: str, candidate: str) -> bool:
    container_key = _speech_key(container)
    candidate_key = _speech_key(candidate)
    return bool(candidate_key and candidate_key in container_key)


def _has_explicit_test_result(value: str) -> bool:
    return bool(re.search(
        r"测试|tests?|pytest|unittest|lint|build|构建|编译|通过|passed|failed",
        value or "",
        flags=re.IGNORECASE,
    ))


def speech_text(brief: Brief, max_chars: int = 260) -> str:
    summary = _speech_clause(brief.summary)
    opening = {
        "success": "已经处理好了",
        "failure": "这次还没有处理成功",
        "partial": "主要工作已经完成，不过还有问题",
        "unknown": "这次处理已经结束",
    }.get(brief.status, "这次处理已经结束")

    if summary:
        separator = "：" if brief.status in {"failure", "partial"} else "，"
        outcome = opening + separator + summary
    else:
        outcome = opening

    test_status = _speech_clause(brief.test_status)
    if (
        test_status
        and "未在最终回复" not in brief.test_status
        and _has_explicit_test_result(test_status)
        and not _contains_clause(outcome, test_status)
    ):
        outcome += "，" + test_status

    sentences = [outcome]
    if brief.risks:
        risk = _speech_clause(brief.risks[0])
        if risk and not _contains_clause(outcome, risk):
            sentences.append("不过要注意，" + risk)
    if brief.next_action:
        next_action = _speech_clause(brief.next_action)
        combined = "。".join(sentences)
        if next_action and not _contains_clause(combined, next_action):
            if next_action.startswith("建议"):
                sentences.append(next_action)
            else:
                sentences.append("接下来可以" + next_action)

    text = "。".join(sentence.strip("。 ") for sentence in sentences[:3] if sentence.strip()) + "。"
    text = re.sub(r"(?:[A-Za-z]:\\|/)[^\s，。；]+", "相关文件", text)
    text = re.sub(r"\s+", " ", text)
    spoken = _shorten(text, max_chars)
    if len(text) <= max_chars and spoken and not spoken.endswith(("。", "！", "？", "…")):
        spoken += "。"
    return spoken


def archive_brief(brief: Brief, raw_message: str, include_raw: bool) -> Tuple[Path, Path]:
    created = datetime.fromisoformat(brief.created_at)
    day_dir = user_home() / "briefs" / created.strftime("%Y-%m-%d")
    day_dir.mkdir(parents=True, exist_ok=True)
    stem = created.strftime("%H-%M-%S") + "-" + brief.source_hash[:8]
    json_path = day_dir / f"{stem}.json"
    md_path = day_dir / f"{stem}.md"

    atomic_write_json(json_path, brief.to_dict())
    lines = [
        f"# {brief.title}",
        "",
        f"- 状态：{brief.status}",
        f"- 时间：{brief.created_at}",
        f"- 项目目录：{brief.cwd or '未知'}",
        f"- 用时：{brief.duration_seconds if brief.duration_seconds is not None else '未知'} 秒",
        "",
        "## 简报",
        "",
        brief.summary,
        "",
        "## 变更",
        "",
    ]
    lines.extend([f"- {item}" for item in brief.changes] or ["- 未识别到结构化变更项"])
    lines.extend(["", "## 测试", "", brief.test_status, "", "## 风险与未完成项", ""])
    lines.extend([f"- {item}" for item in brief.risks] or ["- 未识别到明确风险"])
    lines.extend(["", "## 下一步", "", brief.next_action or "未识别到明确下一步。", ""])
    if include_raw:
        lines.extend(["## Codex 最终回复", "", raw_message.strip(), ""])
    atomic_write_text(md_path, "\n".join(lines))
    return md_path, json_path
