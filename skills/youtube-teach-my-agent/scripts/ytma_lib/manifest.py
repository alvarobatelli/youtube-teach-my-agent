"""Skill manifest (manifest.json): paths, load/save and validation."""
from __future__ import annotations

import json
import re
from pathlib import Path

SCHEMA = 1
SOURCE_TYPES = ("video", "channel", "playlist", "theme")
VIDEO_STATUS = ("used", "rejected")
VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[0-9A-Za-z][0-9A-Za-z.-]*)?(?:\+[0-9A-Za-z][0-9A-Za-z.-]*)?$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
FILTER_KEYS = ("match", "since", "min_minutes", "max_minutes")


class SkillError(Exception):
    """A user-facing problem (bad skill name, missing folder, invalid manifest)."""


def ytma_home() -> Path:
    from . import config
    return config.home()


def skills_dir(home: Path | None = None) -> Path:
    return (home or ytma_home()) / "skills"


def library_dir(home: Path | None = None) -> Path:
    return (home or ytma_home()) / "library"


def resolve_skill(arg: str, home: Path | None = None) -> Path:
    """A skill name (under YTMA_HOME/skills) or a folder path."""
    candidate = Path(arg).expanduser()
    if candidate.is_dir() and (
        (candidate / "SKILL.md").exists() or (candidate / "manifest.json").exists()
    ):
        return candidate.resolve()
    if NAME_RE.match(arg):
        named = skills_dir(home) / arg
        if named.is_dir():
            return named
    raise SkillError(f"skill not found: {arg} (a name under {skills_dir(home)} or a folder path)")


def load(skill_dir: Path) -> dict:
    path = Path(skill_dir) / "manifest.json"
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise SkillError(f"manifest.json not found in {skill_dir}") from None
    except (OSError, json.JSONDecodeError) as exc:
        raise SkillError(f"manifest.json unreadable in {skill_dir}: {exc}") from None


def save(skill_dir: Path, data: dict) -> None:
    path = Path(skill_dir) / "manifest.json"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def skill_name(skill_dir: Path) -> str:
    """Name from the manifest when readable, else the folder name."""
    try:
        name = load(skill_dir).get("name")
    except SkillError:
        name = None
    return name if isinstance(name, str) and name else Path(skill_dir).name


def _check_filters(filters, where: str, errors: list[str]) -> None:
    if filters is None:
        return
    if not isinstance(filters, dict):
        errors.append(f"{where}.filters must be an object")
        return
    for key in filters:
        if key not in FILTER_KEYS:
            errors.append(f"{where}.filters has unknown key {key!r}")
    match = filters.get("match", [])
    if not isinstance(match, list) or not all(isinstance(w, str) for w in match):
        errors.append(f"{where}.filters.match must be a list of strings")
    since = filters.get("since")
    if since is not None and not (isinstance(since, str) and DATE_RE.match(since)):
        errors.append(f"{where}.filters.since must be YYYY-MM-DD or null")
    for key in ("min_minutes", "max_minutes"):
        val = filters.get(key)
        if val is not None and (isinstance(val, bool) or not isinstance(val, (int, float))):
            errors.append(f"{where}.filters.{key} must be a number or null")


def _check_source(src, i: int, errors: list[str]) -> None:
    where = f"sources[{i}]"
    if not isinstance(src, dict):
        errors.append(f"{where} must be an object")
        return
    kind = src.get("type")
    if kind not in SOURCE_TYPES:
        errors.append(f"{where}.type must be one of {', '.join(SOURCE_TYPES)}")
        return
    if kind == "video":
        if not (isinstance(src.get("id"), str) and VIDEO_ID_RE.match(src["id"])):
            errors.append(f"{where}.id must be an 11-character video id")
    elif kind == "theme":
        if not (isinstance(src.get("query"), str) and src["query"].strip()):
            errors.append(f"{where}.query must be a non-empty string")
    else:
        if not (isinstance(src.get("url"), str) and src["url"].strip()):
            errors.append(f"{where}.url must be a non-empty string")
    if kind != "video":
        _check_filters(src.get("filters"), where, errors)
    if "removed" in src and not isinstance(src["removed"], bool):
        errors.append(f"{where}.removed must be true or false")


def validate(data) -> list[str]:
    """Problems found in a manifest, as short messages. Empty list = valid."""
    if not isinstance(data, dict):
        return ["manifest must be a JSON object"]
    errors: list[str] = []
    if data.get("schema") != SCHEMA:
        errors.append(f"schema must be {SCHEMA}")
    name = data.get("name")
    if not (isinstance(name, str) and NAME_RE.match(name)):
        errors.append("name must be letters, digits, '.', '_' or '-' (no spaces or slashes)")
    if not (isinstance(data.get("version"), str) and VERSION_RE.match(data["version"])):
        errors.append("version must look like 1.0.0")
    if not (isinstance(data.get("language"), str) and data["language"].strip()):
        errors.append("language must be a non-empty string")
    scope = data.get("scope")
    if not isinstance(scope, dict):
        errors.append("scope must be an object with include and exclude lists")
    else:
        for key in ("include", "exclude"):
            val = scope.get(key)
            if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
                errors.append(f"scope.{key} must be a list of strings")
    sources = data.get("sources")
    if not isinstance(sources, list):
        errors.append("sources must be a list")
        sources = []
    for i, src in enumerate(sources):
        _check_source(src, i, errors)
    videos = data.get("videos")
    if not isinstance(videos, dict):
        errors.append("videos must be an object")
        videos = {}
    for vid, entry in videos.items():
        where = f"videos[{vid}]"
        if not VIDEO_ID_RE.match(vid):
            errors.append(f"{where}: key is not an 11-character video id")
        if not isinstance(entry, dict):
            errors.append(f"{where} must be an object")
            continue
        if entry.get("status") not in VIDEO_STATUS:
            errors.append(f"{where}.status must be used or rejected")
        idx = entry.get("source")
        if idx is not None and (
            isinstance(idx, bool) or not isinstance(idx, int) or not 0 <= idx < len(sources)
        ):
            errors.append(f"{where}.source must be a valid index into sources or null")
        added = entry.get("added")
        if added is not None and not (isinstance(added, str) and DATE_RE.match(added)):
            errors.append(f"{where}.added must be YYYY-MM-DD")
    if "removed_sources" in data:
        errors.append("removed_sources is not used any more: set \"removed\": true on the source "
                      "and keep it in place (indexes in videos[].source must not shift)")
    if not isinstance(data.get("made_with"), str):
        errors.append("made_with must be a string")
    return errors


def seen_ids(data: dict) -> set[str]:
    """Video ids the skill already decided about (used or rejected) plus video sources."""
    ids = set(data.get("videos", {}))
    for src in data.get("sources", []):
        if isinstance(src, dict) and src.get("type") == "video" and src.get("id"):
            ids.add(src["id"])
    return ids


def rejected_ids(data: dict) -> set[str]:
    return {
        vid for vid, e in data.get("videos", {}).items()
        if isinstance(e, dict) and e.get("status") == "rejected"
    }


def is_removed(src) -> bool:
    return isinstance(src, dict) and src.get("removed") is True


def removed_video_ids(data: dict) -> set[str]:
    """Video ids that belong to a removed source (any type): the id of a removed video
    source, and every video whose ``source`` index points at a removed source."""
    sources = data.get("sources")
    sources = sources if isinstance(sources, list) else []
    ids = {s["id"] for s in sources
           if is_removed(s) and s.get("type") == "video" and isinstance(s.get("id"), str)}
    gone = {i for i, s in enumerate(sources) if is_removed(s)}
    for vid, entry in (data.get("videos") or {}).items():
        idx = entry.get("source") if isinstance(entry, dict) else None
        if isinstance(idx, int) and not isinstance(idx, bool) and idx in gone:
            ids.add(vid)
    return ids
