from __future__ import annotations

import json
import re
from typing import Any, Dict, Iterable, List, Tuple

from brief import Brief, candidate_lines


_TYPE_PRIORITY = {
    "status": 0,
    "failure": 1,
    "test": 2,
    "metric": 3,
    "change": 4,
    "risk": 5,
    "next": 6,
    "evidence": 7,
}

_FAILURE_RE = re.compile(
    r"未通过|失败|报错|错误|无法|阻塞|未完成|仍有问题|failed|failure|error|exception|blocked",
    re.IGNORECASE,
)
_TEST_RE = re.compile(
    r"测试|pytest|unittest|lint|构建|编译|build|compile|tests?|passed",
    re.IGNORECASE,
)
_METRIC_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:项|个|秒|分钟|小时|%|MB|GB|ms|s)?", re.IGNORECASE)
_CHANGE_RE = re.compile(
    r"已完成|完成了|新增|修改|修复|更新|删除|重构|实现|生成|创建|added|changed|fixed|updated|removed|implemented|created",
    re.IGNORECASE,
)
_RISK_RE = re.compile(
    r"风险|注意|尚未|仍需|限制|警告|warning|risk|remaining|todo|未验证",
    re.IGNORECASE,
)
_NEXT_RE = re.compile(r"下一步|接下来|后续|建议|recommend|next", re.IGNORECASE)
_URL_RE = re.compile(r"https?://|www\.", re.IGNORECASE)
_PATH_RE = re.compile(r"(?:[A-Za-z]:\\|/home/|/Users/|/var/|/tmp/)", re.IGNORECASE)
_SECRET_RE = re.compile(
    r"(?:api[_ -]?key|access[_ -]?token|secret|password|passwd|authorization)\s*[:=]|"
    r"\b(?:sk|ghp|github_pat)-?[A-Za-z0-9_-]{16,}",
    re.IGNORECASE,
)


def _status_text(status: str) -> str:
    return {
        "success": "任务已完成。",
        "partial": "任务仅部分完成，仍有未解决事项。",
        "failure": "任务未成功完成，仍有明确问题。",
        "unknown": "任务已经结束，但结果状态尚未明确。",
    }.get(status, "任务已经结束，但结果状态尚未明确。")


def _fact_type(text: str) -> str:
    if _FAILURE_RE.search(text):
        return "failure"
    if _TEST_RE.search(text):
        return "test"
    if _METRIC_RE.search(text):
        return "metric"
    if _CHANGE_RE.search(text):
        return "change"
    if _RISK_RE.search(text):
        return "risk"
    if _NEXT_RE.search(text):
        return "next"
    return "evidence"


def _safe_line(text: str) -> str:
    text = re.sub(r"\s+", " ", text or "").strip(" -—•\t")
    if not text or _URL_RE.search(text) or _PATH_RE.search(text) or _SECRET_RE.search(text):
        return ""
    return text[:320].rstrip()


def _dedupe_key(text: str) -> str:
    return re.sub(r"\W+", "", text).lower()


def _is_duplicate(key: str, existing: Iterable[str]) -> bool:
    for previous in existing:
        if key == previous:
            return True
        shorter, longer = sorted((key, previous), key=len)
        if len(shorter) >= 12 and shorter in longer and len(longer) - len(shorter) <= 10:
            return True
    return False


def _compact_length(package: Dict[str, Any]) -> int:
    return len(json.dumps(package, ensure_ascii=False, separators=(",", ":")))


def build_candidate_package(message: str, brief: Brief, max_chars: int = 2000) -> Dict[str, Any]:
    limit = min(2000, max(160, int(max_chars)))
    raw: List[Tuple[int, int, str, str]] = [
        (_TYPE_PRIORITY["status"], 0, "status", _status_text(brief.status))
    ]
    for order, line in enumerate(candidate_lines(message), start=1):
        safe = _safe_line(line)
        if not safe:
            continue
        fact_type = _fact_type(safe)
        raw.append((_TYPE_PRIORITY[fact_type], order, fact_type, safe))

    raw.sort(key=lambda item: (item[0], item[1]))
    package: Dict[str, Any] = {"status": brief.status, "facts": []}
    seen: List[str] = []
    for _priority, _order, fact_type, text in raw:
        key = _dedupe_key(text)
        if not key or _is_duplicate(key, seen):
            continue
        fact = {"id": f"F{len(package['facts']) + 1}", "type": fact_type, "text": text}
        trial = {"status": package["status"], "facts": [*package["facts"], fact]}
        if _compact_length(trial) > limit:
            continue
        package["facts"].append(fact)
        seen.append(key)
    return package
