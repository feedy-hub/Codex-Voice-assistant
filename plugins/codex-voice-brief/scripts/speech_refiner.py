from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from runtime import atomic_write_json, user_home


PROMPT_VERSION = "brief-refiner-v1"
Transport = Callable[[str, Dict[str, str], Dict[str, Any], float, int], Dict[str, Any]]

_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_UNSAFE_RE = re.compile(
    r"https?://|www\.|(?:[A-Za-z]:\\)|/home/|/Users/|```|`|\*\*|__|!\[|\[[^\]]+\]\(",
    re.IGNORECASE,
)
_FAILURE_MARKERS = re.compile(r"未|失败|问题|无法|错误|阻塞|没有完成|未完成")
_PARTIAL_MARKERS = re.compile(r"部分|但|不过|仍|未|问题|风险|尚")
_CONTRADICTORY_SUCCESS_RE = re.compile(r"没有问题|无任何问题|已经全部完成|全部顺利完成|所有测试(?:均|全部)?通过")
_EXPLICIT_UNRESOLVED_RE = re.compile(r"未通过|失败|仍有|尚未|但|不过|风险|限制|无法|错误|阻塞")


def _settings(config: Dict[str, Any]) -> Dict[str, Any]:
    value = config.get("speech_refinement", {})
    return value if isinstance(value, dict) else {}


def _endpoint(base_url: str) -> str:
    base = str(base_url or "").strip().rstrip("/")
    return base if base.endswith("/chat/completions") else base + "/chat/completions"


def _post_json(
    url: str,
    headers: Dict[str, str],
    payload: Dict[str, Any],
    timeout: float,
    max_response_bytes: int,
) -> Dict[str, Any]:
    data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read(max_response_bytes + 1)
    if len(raw) > max_response_bytes:
        raise ValueError("refinement response exceeds size limit")
    parsed = json.loads(raw.decode("utf-8"))
    if not isinstance(parsed, dict):
        raise ValueError("refinement response must be an object")
    return parsed


def validate_refinement(
    payload: Any,
    candidate_package: Dict[str, Any],
    config: Dict[str, Any],
) -> Optional[str]:
    if not isinstance(payload, dict) or set(payload) != {"speech", "fact_ids"}:
        return None
    speech = payload.get("speech")
    fact_ids = payload.get("fact_ids")
    if not isinstance(speech, str) or not speech.strip():
        return None
    speech = re.sub(r"\s+", " ", speech).strip()
    maximum = max(20, int(_settings(config).get("speech_max_chars", 120)))
    if len(speech) > maximum or _UNSAFE_RE.search(speech):
        return None
    if not isinstance(fact_ids, list) or not fact_ids or not all(isinstance(item, str) for item in fact_ids):
        return None
    if len(set(fact_ids)) != len(fact_ids):
        return None

    facts = candidate_package.get("facts", [])
    if not isinstance(facts, list):
        return None
    fact_map = {
        str(fact.get("id")): str(fact.get("text", ""))
        for fact in facts
        if isinstance(fact, dict) and fact.get("id")
    }
    if any(fact_id not in fact_map for fact_id in fact_ids):
        return None
    cited_text = " ".join(fact_map[fact_id] for fact_id in fact_ids)
    if any(number not in _NUMBER_RE.findall(cited_text) for number in _NUMBER_RE.findall(speech)):
        return None

    status = str(candidate_package.get("status") or "unknown")
    if status == "failure":
        if not _FAILURE_MARKERS.search(speech) or _CONTRADICTORY_SUCCESS_RE.search(speech):
            return None
    if status == "partial":
        if not _PARTIAL_MARKERS.search(speech):
            return None
        if _CONTRADICTORY_SUCCESS_RE.search(speech) and not _EXPLICIT_UNRESOLVED_RE.search(speech):
            return None
    return speech


def _cache_key(job: Dict[str, Any], settings: Dict[str, Any]) -> str:
    material = {
        "source_hash": str(job.get("source_hash") or ""),
        "model": str(settings.get("model") or ""),
        "prompt_version": PROMPT_VERSION,
        "candidate_facts": job.get("candidate_facts"),
        "speech_max_chars": int(settings.get("speech_max_chars", 120)),
    }
    raw = json.dumps(material, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _cache_path(job: Dict[str, Any], settings: Dict[str, Any]) -> Path:
    return user_home() / "cache" / "speech-refinement" / f"{_cache_key(job, settings)}.json"


def _request_payload(job: Dict[str, Any], settings: Dict[str, Any]) -> Dict[str, Any]:
    instruction = (
        "你是任务播报编辑器。只能依据候选事实，用简洁自然的中文生成一到三句话。"
        "必须保留失败、未完成、未验证和关键数字。不要编造。"
        "只返回JSON对象，且只能包含speech和fact_ids两个字段；fact_ids列出speech依据的事实编号。"
        "不要解释、Markdown、路径、URL或额外字段。"
    )
    user_payload = {
        "status": job.get("brief_status"),
        "candidate_facts": job.get("candidate_facts"),
        "target_chars": [
            int(settings.get("speech_min_chars", 60)),
            int(settings.get("speech_max_chars", 120)),
        ],
    }
    return {
        "model": str(settings.get("model") or ""),
        "temperature": 0.1,
        "max_tokens": 220,
        "messages": [
            {"role": "system", "content": instruction},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False, separators=(",", ":"))},
        ],
    }


def refine_speech(
    job: Dict[str, Any],
    config: Dict[str, Any],
    transport: Optional[Transport] = None,
) -> Optional[str]:
    settings = _settings(config)
    if not settings.get("enabled", False):
        return None
    base_url = str(settings.get("base_url") or "").strip()
    model = str(settings.get("model") or "").strip()
    key_name = str(settings.get("api_key_env") or "CODEX_VOICE_BRIEF_API_KEY").strip()
    api_key = os.environ.get(key_name, "").strip() if key_name else ""
    candidate_package = job.get("candidate_facts")
    if not base_url or not model or not api_key or not isinstance(candidate_package, dict):
        return None

    cache_enabled = bool(settings.get("cache_enabled", True))
    cache_path = _cache_path(job, settings)
    if cache_enabled and cache_path.exists():
        try:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            validated = validate_refinement(cached, candidate_package, config)
            if validated:
                return validated
        except Exception:
            pass

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json; charset=utf-8",
        "Accept": "application/json",
    }
    timeout = max(1.0, float(settings.get("timeout_seconds", 5)))
    try:
        response = (transport or _post_json)(
            _endpoint(base_url),
            headers,
            _request_payload(job, settings),
            timeout,
            32768,
        )
        content = response["choices"][0]["message"]["content"]
        if not isinstance(content, str):
            return None
        parsed = json.loads(content)
        speech = validate_refinement(parsed, candidate_package, config)
        if not speech:
            return None
        if cache_enabled:
            atomic_write_json(cache_path, parsed)
        return speech
    except Exception:
        return None
