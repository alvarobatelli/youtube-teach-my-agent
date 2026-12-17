"""Which files a generated skill may hold, and the frontmatter of its SKILL.md."""
from __future__ import annotations

import os
import re
from pathlib import Path

TOP_FILES = ("SKILL.md", "disagreements.md", "gaps.md", "house-rules.md", "sources.md",
             "manifest.json", "CHANGELOG.md")
REQUIRED_FILES = TOP_FILES  # every one of them must exist, plus at least one topics/*.md
SKILL_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
BLOCK_MARKS = (">", "|", ">-", "|-", ">+", "|+")


def read_text(path: Path) -> str:
    """All skill text is read as UTF-8, with or without a byte order mark."""
    return Path(path).read_text(encoding="utf-8-sig", errors="replace")


def is_allowed(rel: str) -> bool:
    """``rel`` is a posix path inside the skill folder."""
    parts = rel.split("/")
    if len(parts) == 1:
        return rel in TOP_FILES
    return len(parts) == 2 and parts[0] == "topics" and parts[1].lower().endswith(".md") \
        and len(parts[1]) > 3


def classify(skill_dir: Path) -> tuple[list[str], list[str]]:
    """``(allowed, unexpected)`` relative posix paths of what is inside ``skill_dir``.

    Allowed: SKILL.md, topics/*.md, disagreements.md, gaps.md, house-rules.md,
    sources.md, manifest.json, CHANGELOG.md. Links (to a file or a folder) are never
    allowed: they could point anywhere."""
    root = Path(skill_dir)
    allowed: list[str] = []
    unexpected: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        here = Path(dirpath)
        for d in list(dirnames):
            if (here / d).is_symlink():
                dirnames.remove(d)
                unexpected.append((here / d).relative_to(root).as_posix())
        for f in filenames:
            path = here / f
            rel = path.relative_to(root).as_posix()
            if path.is_symlink() or not is_allowed(rel):
                unexpected.append(rel)
            else:
                allowed.append(rel)
    return sorted(allowed), sorted(unexpected)


def frontmatter(text: str) -> tuple[dict[str, str], dict[str, list[str]], bool]:
    """Read the ``---`` block at the top of a SKILL.md.

    Returns ``(values, raw, closed)``: ``values`` has surrounding quotes removed,
    ``raw[key]`` is the text after the colon followed by the continuation lines,
    ``closed`` says whether the closing ``---`` was found."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, {}, True
    values: dict[str, str] = {}
    raw: dict[str, list[str]] = {}
    key = None
    closed = False
    for line in lines[1:]:
        if line.strip() == "---":
            closed = True
            break
        if line[:1] in (" ", "\t") and key:
            values[key] = (values[key] + " " + line.strip()).strip()
            raw[key].append(line.strip())
            continue
        k, sep, v = line.partition(":")
        if not sep:
            continue
        key = k.strip()
        first = v.strip()
        values[key] = "" if first in BLOCK_MARKS else first.strip("\"'")
        raw[key] = [first]
    return values, raw, closed


def yaml_problem(raw: list[str]) -> str | None:
    """Why a frontmatter value would not parse as YAML, or None.

    A plain (unquoted) value cannot contain ``": "``: the rest of the line would read
    as a nested mapping and the whole SKILL.md frontmatter would be rejected."""
    first = raw[0] if raw else ""
    if not first or first[0] in "\"'" or first in BLOCK_MARKS:
        return None
    text = " ".join(raw)
    if ": " in text or text.endswith(":"):
        return "contains an unquoted ': ' (invalid YAML); put the whole value in double quotes"
    return None
