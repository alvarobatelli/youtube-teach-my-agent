"""Check a generated skill against its sources (no network, no AI)."""
from __future__ import annotations

import datetime
import json
import random
from pathlib import Path

from . import citations as cit
from . import manifest as mf
from . import skillfiles as sf
from . import suspicious

REQUIRED_FILES = sf.REQUIRED_FILES
SKILL_MAX_LINES = 300
TOPIC_MAX_LINES = 400
MAX_PLACEHOLDER_REPORTS = 10


class _Report:
    def __init__(self):
        self.errors: list[dict] = []
        self.warnings: list[dict] = []

    def error(self, code, msg, file=None, line=None):
        self.errors.append({"code": code, "file": file, "line": line, "message": msg})

    def warn(self, code, msg, file=None, line=None):
        self.warnings.append({"code": code, "file": file, "line": line, "message": msg})


def _load_video(lib: Path, vid: str, cache: dict):
    if vid not in cache:
        meta, blocks = None, None
        try:
            meta = json.loads((lib / vid / "meta.json").read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            pass
        try:
            blocks = cit.parse_transcript((lib / vid / "transcript.txt").read_text(encoding="utf-8-sig"))
        except OSError:
            pass
        cache[vid] = (meta, blocks)
    return cache[vid]


def _check_citation(c, rel, lib, cache, rep):
    """Returns the transcript blocks when the citation is usable for sampling."""
    meta, blocks = _load_video(lib, c.video_id, cache)
    if meta is None:
        rep.error("video-not-in-library", f"video {c.video_id} is not in the library", rel, c.line)
        return None
    if c.seconds < 0:
        rep.error("bad-time", f"invalid time {c.stamp} for {c.video_id}", rel, c.line)
        return None
    dur = meta.get("duration_s")
    if isinstance(dur, (int, float)) and c.seconds > dur:
        rep.error("time-beyond-duration",
                  f"{c.stamp} is past the end of {c.video_id} ({cit.format_time(dur)})", rel, c.line)
    if c.quote is None:
        return blocks
    if cit.word_count(c.quote) > cit.MAX_QUOTE_WORDS:
        rep.error("quote-too-long", f"quote has more than {cit.MAX_QUOTE_WORDS} words", rel, c.line)
    if not blocks:
        rep.error("no-transcript", f"no transcript for {c.video_id}, quote cannot be checked", rel, c.line)
        return None
    status, score = cit.quote_check(c.quote, blocks, c.seconds)
    if status == "missing":
        rep.error("quote-not-found",
                  f"quote not found within 90 s of {c.stamp} in {c.video_id} (similarity {score:.2f})",
                  rel, c.line)
    elif status == "approximate":
        rep.warn("quote-approximate",
                 f"quote is close to, but not the same as, the transcript at {c.stamp} in "
                 f"{c.video_id} (similarity {score:.2f}); compare both, one word can change the meaning",
                 rel, c.line)
    return blocks


def _newest(ids, lib, cache):
    dates = []
    for vid in ids:
        meta, _ = _load_video(lib, vid, cache)
        if meta and isinstance(meta.get("upload_date"), str):
            dates.append(meta["upload_date"])
    return max(dates) if dates else None


def _check_skill_md(text: str, skill_dir: Path, data, rep: _Report) -> None:
    values, raw, closed = sf.frontmatter(text)
    for key in ("name", "description"):
        if not values.get(key):
            rep.error("frontmatter", f"SKILL.md frontmatter has no {key}", "SKILL.md", 1)
    if not closed:
        rep.error("frontmatter", "SKILL.md frontmatter is not closed with a second ---", "SKILL.md", 1)
    name = values.get("name")
    if name:
        folder = skill_dir.resolve().name
        manifest_name = data.get("name") if isinstance(data, dict) else None
        if not sf.SKILL_NAME_RE.match(name):
            rep.error("frontmatter-name", f"name {name!r} must be lowercase letters, digits and "
                      "hyphens (at most 64, starting with a letter or digit)", "SKILL.md", 1)
        if name != folder:
            rep.error("frontmatter-name", f"name {name!r} differs from the folder name {folder!r}",
                      "SKILL.md", 1)
        if isinstance(manifest_name, str) and name != manifest_name:
            rep.error("frontmatter-name",
                      f"name {name!r} differs from the name in manifest.json ({manifest_name!r})",
                      "SKILL.md", 1)
    for key in ("name", "description"):
        problem = sf.yaml_problem(raw.get(key, []))
        if problem:
            rep.error("frontmatter-yaml", f"frontmatter {key} {problem}", "SKILL.md", 1)
    if len(text.splitlines()) > SKILL_MAX_LINES:
        rep.error("too-long", f"SKILL.md has more than {SKILL_MAX_LINES} lines", "SKILL.md")


def verify(skill_dir, home: Path | None = None, sample: int = 0, seed: int | None = None,
           stale_months: int = 12, today: datetime.date | None = None) -> dict:
    skill_dir = Path(skill_dir)
    lib = mf.library_dir(home)
    rep = _Report()
    allowed, unexpected = sf.classify(skill_dir)
    for name in REQUIRED_FILES:
        if name not in allowed:
            rep.error("missing-file", f"required file missing: {name}", name)
    for rel in unexpected:
        rep.error("unexpected-file",
                  f"{rel} is not part of a generated skill; remove it (install copies only SKILL.md, "
                  "topics/*.md, disagreements.md, gaps.md, house-rules.md, sources.md, "
                  "manifest.json and CHANGELOG.md)", rel)
    topics = [r for r in allowed if r.startswith("topics/")]
    if not topics:
        rep.error("missing-file", "topics/ needs at least one .md file", "topics")

    texts = {rel: sf.read_text(skill_dir / rel) for rel in allowed}
    for rel, text in texts.items():
        for n, line in enumerate(text.splitlines(), start=1):
            if "{{" in line:
                shown = sum(1 for e in rep.errors if e["code"] == "placeholder" and e["file"] == rel)
                if shown < MAX_PLACEHOLDER_REPORTS:
                    rep.error("placeholder", "template placeholder '{{' left in the text; "
                              "fill it in or remove it", rel, n)

    data = None
    if "manifest.json" in allowed:
        try:
            data = mf.load(skill_dir)
            for msg in mf.validate(data):
                rep.error("manifest", msg, "manifest.json")
        except mf.SkillError as exc:
            rep.error("manifest", str(exc), "manifest.json")
    skill_md = texts.get("SKILL.md")
    if skill_md is not None:
        _check_skill_md(skill_md, skill_dir, data, rep)
    for rel in topics:
        if len(texts[rel].splitlines()) > TOPIC_MAX_LINES:
            rep.error("too-long", f"{rel} has more than {TOPIC_MAX_LINES} lines", rel)
    dead = (mf.removed_video_ids(data) | mf.rejected_ids(data)) if isinstance(data, dict) else set()

    cache: dict = {}
    pool: list[dict] = []
    n_cites = 0
    cited_all: set[str] = set()
    for rel, text in texts.items():
        for n, msg in suspicious.scan(text):
            rep.warn("suspicious", msg, rel, n)
        for c in cit.find_citations(text):
            n_cites += 1
            cited_all.add(c.video_id)
            blocks = _check_citation(c, rel, lib, cache, rep)
            if blocks:
                pool.append({"file": rel, "line": c.line, "video": c.video_id, "at": c.stamp,
                             "link": cit.link(c.video_id, c.seconds), "quote": c.quote,
                             "_t": c.seconds, "_blocks": blocks})

    today = today or datetime.date.today()
    cutoff = (today - datetime.timedelta(days=round(stale_months * 30.44))).isoformat()
    n_rules = 0
    for rel in topics:
        for rule in cit.split_rules(texts[rel]):
            n_rules += 1
            ids = {c.video_id for c in rule.citations}
            if not ids:
                rep.warn("rule-no-citation", f"rule without a citation: {rule.title}", rel, rule.line)
                continue
            if ids <= dead:
                rep.warn("rule-sources-removed",
                         f"every source of this rule was removed or rejected: {rule.title}", rel, rule.line)
            newest = _newest(ids, lib, cache)
            if newest and newest < cutoff:
                rep.warn("rule-stale",
                         f"newest source is from {newest}, older than {stale_months} months: {rule.title}",
                         rel, rule.line)

    picked = []
    if sample > 0 and pool:
        rng = random.Random(seed)
        for item in rng.sample(pool, min(sample, len(pool))):
            out = {k: v for k, v in item.items() if not k.startswith("_")}
            out["excerpt"] = cit.excerpt(item["_blocks"], item["_t"])
            picked.append(out)

    return {
        "ok": not rep.errors,
        "errors": rep.errors,
        "warnings": rep.warnings,
        "sample": picked,
        "stats": {"rules": n_rules, "citations": n_cites, "videos_cited": len(cited_all),
                  "topics": len(topics),
                  "skill_md_lines": len(skill_md.splitlines()) if skill_md else 0},
    }
