"""Find videos a skill has not seen yet. Read-only: nothing is written or downloaded.

Channels use the long-form uploads feed (15 newest, no Shorts; the plain channel feed
if that one answers an HTTP error); if all 15 are unseen the channel listing
completes the picture back to the newest video already seen. Removed sources
(``"removed": true``) are skipped. Playlists use the
listing, themes use a search. A user's own video list never grows by itself.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from . import manifest as mf

RSS_FULL = 15
FALLBACK_LIMIT = 200
THEME_LIMIT = 20
UNKNOWN_SECONDS = 900  # assumed length when the feed does not say


def _yt():
    from . import youtube
    return youtube


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", (text or "").lower())
    return "".join(c for c in text if not unicodedata.combining(c))


def est_tokens(duration_s) -> int:
    from . import estimate
    known = isinstance(duration_s, (int, float)) and duration_s > 0
    return estimate.est_tokens(duration_s if known else UNKNOWN_SECONDS)


def totals(videos: list[dict]) -> dict:
    known = [v["duration_s"] for v in videos if isinstance(v.get("duration_s"), (int, float))]
    return {
        "count": len(videos),
        "hours": round(sum(known) / 3600, 1),
        "est_tokens": sum(est_tokens(v.get("duration_s")) for v in videos),
        "unknown_duration": len(videos) - len(known),
    }


def apply_filters(videos: list[dict], filters: dict | None, exclude: list[str]) -> tuple[list[dict], int]:
    """Title-only filtering (the agent does the fine judgement). Returns (kept, dropped)."""
    filters = filters or {}
    match = [_fold(w) for w in filters.get("match") or [] if w]
    since = filters.get("since")
    lo, hi = filters.get("min_minutes"), filters.get("max_minutes")
    bad = [_fold(w) for w in exclude or [] if w]
    kept = []
    for v in videos:
        title = _fold(v.get("title"))
        date, dur = v.get("upload_date"), v.get("duration_s")
        if match and not any(w in title for w in match):
            continue
        if bad and any(w in title for w in bad):
            continue
        if since and date and date < since:
            continue
        if isinstance(dur, (int, float)) and (
            (lo is not None and dur < lo * 60) or (hi is not None and dur > hi * 60)
        ):
            continue
        kept.append(v)
    return kept, len(videos) - len(kept)


def _feed(channel_id: str):
    """``(channel name, entries, feed kind)``; tests replace this."""
    from . import channel_feed
    return channel_feed.read(channel_id)


def _rss_video(entry: dict, channel_id: str, channel: str | None = None) -> dict:
    return {"id": entry["id"], "url": f"https://www.youtube.com/watch?v={entry['id']}",
            "title": entry.get("title"), "channel": entry.get("channel") or channel,
            "channel_id": channel_id, "upload_date": entry.get("published"), "duration_s": None}


def _newest_seen(data: dict, index: int, lib: Path) -> str | None:
    dates = []
    for vid, entry in data.get("videos", {}).items():
        if isinstance(entry, dict) and entry.get("source") == index:
            try:
                meta = json.loads((lib / vid / "meta.json").read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            if isinstance(meta.get("upload_date"), str):
                dates.append(meta["upload_date"])
    return max(dates) if dates else None


def _channel(src, index, data, seen, yt, cookies, lib):
    cid = src.get("channel_id")
    if not cid:
        try:
            cid = yt.channel_id_of(src["url"])
        except Exception:
            cid = None
    entries, name = [], None
    if cid:
        try:
            name, entries, _kind = _feed(cid)
            entries = entries or []
        except Exception:
            entries = []
    if entries:
        unseen = [_rss_video(e, cid, name) for e in entries if e["id"] not in seen]
        if not (len(entries) >= RSS_FULL and len(unseen) == len(entries)):
            return unseen, "rss"
    _, listed = yt.list_source(src["url"], limit=FALLBACK_LIMIT, cookies=cookies)
    newest = _newest_seen(data, index, lib)
    out = [v for v in listed if v["id"] not in seen
           and (newest is None or not v.get("upload_date") or v["upload_date"] >= newest)]
    return out, "list"


def new_for_skill(skill_dir: Path, cookies: str | None = None, home: Path | None = None) -> dict:
    skill_dir = Path(skill_dir)
    data = mf.load(skill_dir)
    problems = mf.validate(data)
    if problems:
        raise mf.SkillError("manifest invalid, run verify: " + "; ".join(problems[:3]))
    lib = mf.library_dir(home)
    seen = mf.seen_ids(data)
    exclude = (data.get("scope") or {}).get("exclude") or []
    yt = _yt()
    claimed: set[str] = set()
    sources, candidates = [], []
    for i, src in enumerate(data["sources"]):
        kind = src["type"]
        entry = {"index": i, "type": kind, "candidates": 0, "excluded": 0, "error": None, "method": None}
        sources.append(entry)
        if mf.is_removed(src):
            entry["method"] = "removed (skipped)"
            continue
        if kind == "video":
            entry["method"] = "fixed list (never grows)"
            continue
        try:
            if kind == "channel":
                found, entry["method"] = _channel(src, i, data, seen, yt, cookies, lib)
            elif kind == "playlist":
                _, listed = yt.list_source(src["url"], cookies=cookies)
                found, entry["method"] = [v for v in listed if v["id"] not in seen], "list"
            else:
                hits = yt.search(src["query"], limit=THEME_LIMIT, lang=src.get("lang"), cookies=cookies)
                found, entry["method"] = [v for v in hits if v["id"] not in seen], "search"
        except Exception as exc:
            entry["error"] = f"{type(exc).__name__}: {exc}"[:300]
            continue
        found, entry["excluded"] = apply_filters(found, src.get("filters"), exclude)
        for v in found:
            if v["id"] in claimed:
                continue
            claimed.add(v["id"])
            candidates.append({**v, "source": i,
                               "in_library": (lib / v["id"] / "meta.json").is_file()})
            entry["candidates"] += 1
    return {"skill": data["name"], "sources": sources, "candidates": candidates,
            "totals": totals(candidates)}


def list_skill_dirs(home: Path | None = None) -> list[Path]:
    root = mf.skills_dir(home)
    if not root.is_dir():
        return []
    return sorted(p for p in root.iterdir() if (p / "manifest.json").is_file())


def summary_line(result: dict) -> str:
    t = result["totals"]
    tokens = t["est_tokens"]
    nice = f"{round(tokens / 1000)}k" if tokens >= 1000 else str(tokens)
    fails = sum(1 for s in result["sources"] if s["error"])
    line = f"{t['count']} new video{'s' if t['count'] != 1 else ''} for {result['skill']}, ~{nice} tokens"
    if t["unknown_duration"]:
        line += f" ({t['unknown_duration']} with unknown length)"
    if fails:
        line += f"; {fails} source{'s' if fails != 1 else ''} failed"
    return line
