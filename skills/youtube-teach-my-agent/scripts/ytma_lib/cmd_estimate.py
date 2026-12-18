"""The estimate command: cost and waves for a list of videos, from metadata only (no captions, no download)."""
import time
from pathlib import Path

from . import cmd_fetch, config, estimate, library, youtube
from .cli import CliError, UsageError, log

WAVE_SIZE = 20
HINTS = cmd_fetch.HINTS
MAX_BLOCKED_IN_A_ROW = cmd_fetch.MAX_BLOCKED_IN_A_ROW


def _row(vid, status, meta=None, **extra):
    meta = meta or {}
    row = {"id": vid, "title": meta.get("title"), "channel": meta.get("channel"),
           "duration_s": meta.get("duration_s"), "status": status, "in_library": False, "has_note": False}
    if status != "ok":
        row["hint"] = HINTS.get(status)
    row.update(extra)
    return row


def _local_row(vid):
    """A video already in the library or with a note: no network call."""
    note = (library.read_note(vid) or "").strip()
    return _row(vid, "ok", library.read_meta(vid), in_library=library.has_video(vid), has_note=bool(note))


def _remote_row(vid, cookies):
    try:
        meta = youtube.video_from_info(youtube.info(vid, cookies=cookies))
    except youtube.YtError as exc:
        status = exc.kind if exc.kind in ("blocked", "unavailable") else "error"
        extra = {} if status != "error" else {"hint": f"{exc.message[:300]}. {HINTS['error']}"}
        return _row(vid, status, **extra)
    except Exception as exc:  # one bad video must not hide the others or the JSON
        return _row(vid, "error", hint=f"{type(exc).__name__}: {str(exc)[:300]}. {HINTS['error']}")
    return _row(vid, "ok", meta)


def _read_refs(args):
    refs = list(args.videos)
    if args.from_file:
        path = Path(args.from_file)
        if not path.is_file():
            raise CliError(f"file not found: {path}")
        for line in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                refs.append(line)
    if not refs:
        raise UsageError("give video ids or links, or --from-file <path>")
    return refs


def _split(ids, size):
    return [ids[i:i + size] for i in range(0, len(ids), size)]


def cmd_estimate(args):
    if args.wave_size < 1:
        raise UsageError("--wave-size must be 1 or more")
    refs = _read_refs(args)
    cfg = config.load_config()
    pause = cfg["pause_s"] if args.pause is None else args.pause
    cookies = getattr(args, "cookies_from_browser", None) or cfg["cookies_from_browser"]
    ids, rows = [], []
    for ref in refs:
        vid = youtube.video_id_of(ref)
        if vid is None:
            rows.append(_row(ref, "unavailable", hint="Not a YouTube video link or 11-character id"))
        elif vid not in ids:
            ids.append(vid)
    blocked_run = 0
    for index, vid in enumerate(ids):
        used_network = False
        if library.has_video(vid) or library.read_note(vid):
            row = _local_row(vid)
        elif blocked_run >= MAX_BLOCKED_IN_A_ROW:
            row = _row(vid, "blocked", hint="Skipped after repeated blocks. " + HINTS["blocked"])
        else:
            row, used_network = _remote_row(vid, cookies), True
        rows.append(row)
        log(f"{vid}: {row['status']}")
        blocked_run = blocked_run + 1 if row["status"] == "blocked" else 0
        if used_network and pause and index < len(ids) - 1:
            time.sleep(pause)
    done = [r["id"] for r in rows if r["status"] == "ok" and r["has_note"]]
    todo = [r for r in rows if r["status"] == "ok" and not r["has_note"]]
    summary = {}
    for row in rows:
        summary[row["status"]] = summary.get(row["status"], 0) + 1
    return {"ok": not (summary.get("blocked") or summary.get("error")), "videos": rows, "summary": summary,
            "totals": estimate.totals(todo), "waves": _split([r["id"] for r in todo], args.wave_size), "done": done}


def register(subparsers):
    p = subparsers.add_parser("estimate", help="metadata only: cost, waves and what is already done for a list of videos")
    p.add_argument("videos", nargs="*", metavar="ID_OR_URL")
    p.add_argument("--from-file", metavar="PATH", help="a text file with one video id or link per line")
    p.add_argument("--wave-size", type=int, default=WAVE_SIZE, help=f"videos per wave (default {WAVE_SIZE})")
    p.add_argument("--pause", type=float, help="seconds between videos fetched from YouTube (default 2)")
    p.add_argument("--cookies-from-browser", metavar="BROWSER", help="use cookies of a browser where you are signed in (e.g. chrome, firefox)")
    p.set_defaults(func=cmd_estimate)
