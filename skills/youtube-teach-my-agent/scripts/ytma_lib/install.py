"""Copy a skill into an agent's skills folder."""
from __future__ import annotations

import shutil
import time
from pathlib import Path

from . import manifest as mf
from . import skillfiles as sf

# agent -> (folder under the home or project dir, tested)
AGENTS = {
    "claude": (".claude/skills", True),
    "codex": (".codex/skills", False),
    "gemini": (".gemini/skills", False),
}
SCOPES = ("user", "project")


def target_path(name: str, agent: str, scope: str = "user", project_dir: Path | None = None,
                home: Path | None = None) -> Path:
    if agent not in AGENTS:
        raise mf.SkillError(f"unknown agent {agent!r} (use {', '.join(AGENTS)})")
    if scope not in SCOPES:
        raise mf.SkillError(f"unknown scope {scope!r} (use user or project)")
    if not mf.NAME_RE.match(name):
        raise mf.SkillError(f"unsafe skill name {name!r}")
    base = Path(project_dir) if scope == "project" and project_dir else (
        Path.cwd() if scope == "project" else (home or Path.home()))
    return base / AGENTS[agent][0] / name


def _rename(src: Path, dst: Path, tries: int = 6) -> None:
    """Rename, retrying a few times: on Windows a virus scanner or the search indexer
    can hold the freshly written files for a moment and the rename fails with 'access denied'."""
    for attempt in range(tries):
        try:
            src.rename(dst)
            return
        except PermissionError:
            if attempt == tries - 1:
                raise
            time.sleep(0.2 * (attempt + 1))


def _remove(path: Path) -> None:
    if path.is_symlink() or path.is_file():
        path.unlink()
    else:
        shutil.rmtree(path)


def install(skill_dir: Path, agent: str, scope: str = "user", project_dir: Path | None = None,
            force: bool = False, home: Path | None = None) -> dict:
    skill_dir = Path(skill_dir)
    name = mf.skill_name(skill_dir)
    if not (skill_dir / "SKILL.md").is_file():
        raise mf.SkillError(f"{skill_dir} has no SKILL.md")
    dest = target_path(name, agent, scope, project_dir, home)
    replaced = False
    if dest.exists() or dest.is_symlink():
        if not force:
            raise mf.SkillError(f"{dest} already exists; use --force to replace it")
        replaced = True
    dest.parent.mkdir(parents=True, exist_ok=True)
    staging = dest.with_name(dest.name + ".ytma-new")
    if staging.exists():
        shutil.rmtree(staging)
    allowed, skipped = sf.classify(skill_dir)
    try:
        for rel in allowed:  # only the files a generated skill is made of
            (staging / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(skill_dir / rel, staging / rel)
    except OSError:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    old = dest.with_name(dest.name + ".ytma-old")
    if replaced:  # keep the old install until the new one is in place
        if old.exists() or old.is_symlink():
            _remove(old)
        _rename(dest, old)
    try:
        _rename(staging, dest)
    except OSError:
        if replaced:
            _rename(old, dest)
        shutil.rmtree(staging, ignore_errors=True)
        raise
    if replaced:
        _remove(old)
    tested = AGENTS[agent][1]
    result = {"installed": True, "skill": name, "agent": agent, "scope": scope,
              "path": str(dest), "replaced": replaced, "tested": tested,
              "files": len(allowed), "skipped": skipped}
    if not tested:
        result["note"] = f"{agent} should work with this skill format but has not been tested"
    return result
