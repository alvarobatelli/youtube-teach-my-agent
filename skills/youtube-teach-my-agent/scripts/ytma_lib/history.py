"""Snapshots of a skill working copy: snapshot, history, undo.

Layout: YTMA_HOME/history/<name>/<YYYYmmdd-HHMMSS-ffffff>__<version>[__undone|__restored]/
The stamp has a fixed width, so sorting the names sorts the snapshots in time order,
whatever order the file system lists them in.
"""
from __future__ import annotations

import datetime
import re
import shutil
from pathlib import Path

from . import manifest as mf

STAMP_FORMAT = "%Y%m%d-%H%M%S-%f"
SNAP_RE = re.compile(
    r"^(?P<ts>\d{8}-\d{6}-\d{6})__(?P<version>\d+\.\d+\.\d+[0-9A-Za-z.+-]*)"
    r"(?:__(?P<kind>undone|restored))?$")


def _now() -> datetime.datetime:
    return datetime.datetime.now()


def history_dir(name: str, home: Path | None = None) -> Path:
    """History folder of a skill. The name becomes a path, so it must be a safe one."""
    if not isinstance(name, str) or not mf.NAME_RE.match(name):
        raise mf.SkillError(
            f"unsafe skill name {name!r}: use letters, digits, '.', '_' or '-' (no slashes or spaces)")
    root = (home or mf.ytma_home()) / "history"
    path = root / name
    if path.resolve().parent != root.resolve():  # belt and braces: stay inside history/
        raise mf.SkillError(f"unsafe skill name {name!r}")
    return path


def _version(skill_dir: Path) -> str:
    """Version from the manifest; ``0.0.0`` when there is no readable manifest.
    A version that is present but not like 1.2.3 is refused (it becomes part of a path)."""
    try:
        v = mf.load(skill_dir).get("version")
    except mf.SkillError:
        return "0.0.0"
    if v is None or v == "":
        return "0.0.0"
    if not isinstance(v, str) or not mf.VERSION_RE.match(v) or "/" in v or "\\" in v:
        raise mf.SkillError(f"unsafe version {v!r} in manifest.json: use 1.2.3 (or 1.2.3-beta.1)")
    return v


def _new_snapshot_dir(root: Path, version: str, suffix: str = "") -> Path:
    """A free folder name. Two snapshots in the same microsecond get consecutive
    stamps, so the counter is part of the sortable stamp."""
    when = _now()
    while True:
        stamp = when.strftime(STAMP_FORMAT)
        if not any(p.name.startswith(stamp + "__") for p in root.iterdir()):
            return root / f"{stamp}__{version}{suffix}"
        when += datetime.timedelta(microseconds=1)


def snapshot(skill_dir: Path, home: Path | None = None, suffix: str = "") -> Path:
    skill_dir = Path(skill_dir)
    root = history_dir(mf.skill_name(skill_dir), home)
    version = _version(skill_dir)
    root.mkdir(parents=True, exist_ok=True)
    dest = _new_snapshot_dir(root, version, suffix)
    shutil.copytree(skill_dir, dest)
    return dest


def list_snapshots(name: str, home: Path | None = None) -> list[dict]:
    """Oldest first (sorted by folder name, which starts with the time stamp)."""
    root = history_dir(name, home)
    if not root.is_dir():
        return []
    items = []
    for p in sorted(root.iterdir(), key=lambda q: q.name):
        m = SNAP_RE.match(p.name)
        if p.is_dir() and m:
            items.append({
                "snapshot": p.name, "path": str(p), "version": m["version"],
                "created": datetime.datetime.strptime(m["ts"], STAMP_FORMAT).isoformat(),
                "kind": m["kind"] or "snapshot",
            })
    return items


def _free_sibling(path: Path, tag: str) -> Path:
    candidate = path.with_name(f"{path.name}.{tag}")
    n = 1
    while candidate.exists() or candidate.is_symlink():
        n += 1
        candidate = path.with_name(f"{path.name}.{tag}{n}")
    return candidate


def undo(skill_dir: Path, home: Path | None = None) -> dict:
    """Restore the latest earlier snapshot; the current state is kept as ``__undone``.
    A snapshot that was restored is marked ``__restored`` so a second undo goes further back.

    Order of work: copy the snapshot next to the skill, move the current folder aside,
    move the copy in, then file the aside in history. Nothing is deleted before the
    replacement is in place, and a failure puts the current folder back."""
    skill_dir = Path(skill_dir)
    name = mf.skill_name(skill_dir)
    root = history_dir(name, home)
    current_version = _version(skill_dir)
    candidates = [s for s in list_snapshots(name, home) if s["kind"] == "snapshot"]
    if not candidates:
        raise mf.SkillError(f"no snapshot to restore for {name}")
    target = Path(candidates[-1]["path"])
    staging = _free_sibling(skill_dir, "ytma-restore")
    aside = _free_sibling(skill_dir, "ytma-aside")
    try:
        shutil.copytree(target, staging)
        skill_dir.rename(aside)
    except OSError as exc:
        shutil.rmtree(staging, ignore_errors=True)
        raise mf.SkillError(f"could not restore {target.name}: {exc}") from None
    try:
        staging.rename(skill_dir)
    except OSError as exc:
        aside.rename(skill_dir)  # put the current state back
        shutil.rmtree(staging, ignore_errors=True)
        raise mf.SkillError(f"could not restore {target.name}: {exc}") from None
    saved = _new_snapshot_dir(root, current_version, "__undone")
    try:
        shutil.move(str(aside), str(saved))
    except OSError as exc:
        raise mf.SkillError(
            f"restored {target.name}, but could not file the previous state in history; "
            f"it is still in {aside}: {exc}") from None
    marked = target.with_name(target.name + "__restored")
    target.rename(marked)
    return {"restored": target.name, "restored_as": marked.name, "undone_saved": saved.name,
            "version": _version(skill_dir)}


def history(skill_dir: Path, home: Path | None = None) -> list[dict]:
    return list_snapshots(mf.skill_name(Path(skill_dir)), home)
