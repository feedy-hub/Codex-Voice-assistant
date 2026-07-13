from __future__ import annotations

import json
import re
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable, Tuple

from runtime import avatar_packs_dir

ALLOWED_IMAGE_EXTENSIONS = {".png", ".gif", ".ppm", ".pgm"}
REQUIRED_STATES = ("idle",)
OPTIONAL_STATES = ("thinking", "working", "testing", "success", "failed", "waiting")


def safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", value.strip()).strip("-").lower()
    return slug[:64] or "custom-avatar"


def _safe_member_path(root: Path, member: str) -> Path:
    target = (root / member).resolve()
    if root.resolve() not in target.parents and target != root.resolve():
        raise ValueError(f"Unsafe ZIP path: {member}")
    return target


def _find_manifest(root: Path) -> Path:
    direct = root / "avatar.json"
    if direct.exists():
        return direct
    matches = list(root.glob("*/avatar.json"))
    if len(matches) == 1:
        return matches[0]
    raise ValueError("角色包中必须包含 avatar.json")


def validate_manifest(manifest: Dict[str, Any], root: Path) -> Dict[str, Any]:
    if not isinstance(manifest, dict):
        raise ValueError("avatar.json 必须是 JSON 对象")
    name = str(manifest.get("name") or "Custom Avatar").strip()
    states = manifest.get("states")
    if not isinstance(states, dict):
        raise ValueError("avatar.json 缺少 states 对象")
    normalized: Dict[str, str] = {}
    for state in REQUIRED_STATES + OPTIONAL_STATES:
        raw = states.get(state)
        if not raw:
            continue
        rel = Path(str(raw))
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError(f"非法资源路径: {raw}")
        file_path = (root / rel).resolve()
        if root.resolve() not in file_path.parents:
            raise ValueError(f"资源必须位于角色包内: {raw}")
        if not file_path.exists() or file_path.suffix.lower() not in ALLOWED_IMAGE_EXTENSIONS:
            raise ValueError(f"找不到受支持的图片: {raw}")
        normalized[state] = rel.as_posix()
    for required in REQUIRED_STATES:
        if required not in normalized:
            raise ValueError(f"角色包缺少必需状态图片: {required}")
    return {
        "name": name[:80],
        "display_name": str(manifest.get("display_name") or name)[:80],
        "version": str(manifest.get("version") or "1.0"),
        "default_voice": str(manifest.get("default_voice") or "")[:100],
        "states": normalized,
    }


def import_avatar_zip(zip_path: Path) -> Tuple[str, Path, Dict[str, Any]]:
    zip_path = zip_path.expanduser().resolve()
    if not zip_path.is_file():
        raise FileNotFoundError(zip_path)
    if zip_path.stat().st_size > 100 * 1024 * 1024:
        raise ValueError("角色包不能超过 100 MB")
    with tempfile.TemporaryDirectory(prefix="codex-avatar-") as temp:
        temp_root = Path(temp)
        with zipfile.ZipFile(zip_path, "r") as archive:
            members = archive.infolist()
            if len(members) > 200:
                raise ValueError("角色包文件数量过多")
            total = sum(item.file_size for item in members)
            if total > 160 * 1024 * 1024:
                raise ValueError("角色包解压后不能超过 160 MB")
            for item in members:
                _safe_member_path(temp_root, item.filename)
            archive.extractall(temp_root)
        manifest_path = _find_manifest(temp_root)
        source_root = manifest_path.parent
        with manifest_path.open("r", encoding="utf-8-sig") as fh:
            manifest = validate_manifest(json.load(fh), source_root)
        slug = safe_slug(str(manifest.get("name") or zip_path.stem))
        destination = avatar_packs_dir() / slug
        if destination.exists():
            suffix = 2
            while (avatar_packs_dir() / f"{slug}-{suffix}").exists():
                suffix += 1
            slug = f"{slug}-{suffix}"
            destination = avatar_packs_dir() / slug
        shutil.copytree(source_root, destination)
        with (destination / "avatar.json").open("w", encoding="utf-8", newline="\n") as fh:
            json.dump(manifest, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        return slug, destination, manifest


def load_avatar_pack(slug: str) -> Tuple[Path, Dict[str, Any]]:
    root = avatar_packs_dir() / safe_slug(slug)
    manifest_path = root / "avatar.json"
    if not manifest_path.exists():
        raise FileNotFoundError(manifest_path)
    with manifest_path.open("r", encoding="utf-8-sig") as fh:
        manifest = validate_manifest(json.load(fh), root)
    return root, manifest


def resolve_state_image(root: Path, manifest: Dict[str, Any], state: str) -> Path:
    states = manifest.get("states", {})
    rel = states.get(state) or states.get("working") or states.get("idle")
    if not rel:
        raise ValueError("角色包没有可用图片")
    return root / str(rel)


def list_avatar_packs() -> Iterable[Tuple[str, str]]:
    if not avatar_packs_dir().exists():
        return []
    result = []
    for child in sorted(avatar_packs_dir().iterdir()):
        if not child.is_dir() or not (child / "avatar.json").exists():
            continue
        try:
            _, manifest = load_avatar_pack(child.name)
            result.append((child.name, str(manifest.get("display_name") or manifest.get("name") or child.name)))
        except Exception:
            continue
    return result
