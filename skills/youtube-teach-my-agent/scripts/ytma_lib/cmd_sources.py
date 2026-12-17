"""Source commands: list, search, add-transcript, show (fetch lives in cmd_fetch.py)."""
import re
import unicodedata
from pathlib import Path

from . import captions, cmd_fetch, config, estimate, library, youtube
from .cli import CliError, UsageError, log

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHORT_SECONDS = 60
LIST_LIMIT = 100
HINTS = cmd_fetch.HINTS


def _fold(text):
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).casefold()


def filter_videos(videos, match=(), since=None, min_minutes=None, max_minutes=None, include_shorts=False):
    """Keep videos by title words (any), date, length. Unknown date or length is kept."""
    words = [_fold(w) for w in match if w and w.strip()]
    out = []
    for video in videos:
        seconds = video.get("duration_s")
        if not include_shorts and seconds is not None and seconds <= SHORT_SECONDS:
            continue
        if words and not any(w in _fold(video.get("title")) for w in words):
            continue
        if since and video.get("upload_date") and video["upload_date"] < since:
            continue
        if seconds is not None and min_minutes is not None and seconds < min_minutes * 60:
            continue
        if seconds is not None and max_minutes is not None and seconds > max_minutes * 60:
            continue
        out.append(video)
    return out


def _cookies(args):
    return getattr(args, "cookies_from_browser", None) or config.load_config()["cookies_from_browser"]


def _mark(videos):
    return [dict(v, in_library=library.has_video(v["id"])) for v in videos]


def _yt_failure(exc):
    raise CliError(f"{exc.message}\n{HINTS.get(exc.kind, '')}".strip())


def cmd_list(args):
    if args.since and not DATE_RE.match(args.since):
        raise UsageError("--since must look like YYYY-MM-DD")
    if args.limit is not None and args.limit < 0:
        raise UsageError("--limit must be 0 (no limit) or more")
    limit = args.limit or None
    filtering = bool(args.match or args.since or args.min_minutes or args.max_minutes)
    scan = limit * 4 if (limit and filtering) else limit
    try:
        source, videos = youtube.list_source(args.url, limit=scan, cookies=_cookies(args))
    except youtube.YtError as exc:
        _yt_failure(exc)
    kept = filter_videos(videos, args.match, args.since, args.min_minutes, args.max_minutes, args.include_shorts)
    # More may exist when the listing stopped at its cap or the filters left more than the limit.
    truncated = bool(limit) and (len(kept) > limit or len(videos) >= scan)
    kept = _mark(kept[:limit] if limit else kept)
    return {"source": source, "listed": len(videos), "limit": limit, "truncated": truncated, "videos": kept,
            "totals": estimate.totals(kept), "undated": sum(1 for v in kept if not v.get("upload_date"))}


def cmd_search(args):
    """--lang is metadata for the agent (the audience's language); YouTube is not asked to filter by it."""
    try:
        videos = youtube.search(args.query, limit=args.limit, cookies=_cookies(args))
    except youtube.YtError as exc:
        _yt_failure(exc)
    videos = _mark(videos)
    return {"query": args.query, "lang": args.lang, "videos": videos, "totals": estimate.totals(videos)}


# ---- add-transcript and show -------------------------------------------

def cmd_add_transcript(args):
    vid = youtube.video_id_of(args.id)
    if vid is None:
        raise UsageError("not a YouTube video link or 11-character id")
    path = Path(args.file)
    if not path.is_file():
        raise CliError(f"file not found: {path}")
    try:
        blocks = captions.blocks_from_text(path.read_text(encoding="utf-8-sig", errors="replace"))
    except ValueError as exc:
        raise CliError(str(exc))
    meta = library.read_meta(vid)
    complete = bool(meta)
    if not meta:
        try:
            meta = youtube.video_from_info(youtube.info(vid, cookies=_cookies(args)))
            meta["language"] = None
            meta["license"] = None
            complete = True
        except youtube.YtError as exc:
            log(f"warning: video details unavailable ({exc.message[:120]}); saved with the id only")
            meta = {"id": vid, "url": youtube.video_url(vid), "title": None, "channel": None, "channel_id": None,
                    "upload_date": None, "duration_s": None, "language": None, "license": None}
    meta.update(caption_source="imported", caption_lang=meta.get("language"), fetched_at=cmd_fetch.now_iso(),
                words=captions.count_words(blocks))
    library.write_video(vid, meta, captions.format_transcript(blocks))
    return {"ok": True, "id": vid, "title": meta.get("title"), "caption_source": "imported", "words": meta["words"],
            "est_tokens": estimate.est_tokens(meta.get("duration_s"), meta["words"]), "details_complete": complete}


def cmd_show(args):
    vid = youtube.video_id_of(args.id)
    if vid is None:
        raise UsageError("not a YouTube video link or 11-character id")
    text = library.read_transcript(vid)
    meta = library.read_meta(vid)
    if text is None or meta is None:
        raise CliError(f"{vid} is not in the library; run fetch first")
    blocks = captions.parse_transcript(text)
    window = None
    if args.at is not None:
        try:
            centre = captions.parse_ts(args.at)
        except ValueError as exc:
            raise UsageError(str(exc))
        low, high = max(0, centre - args.window / 2), centre + args.window / 2
        window = [captions.fmt_ts(low), captions.fmt_ts(high)]
        ends = [b[0] for b in blocks[1:]] + [float("inf")]
        blocks = [b for b, end in zip(blocks, ends) if end > low and b[0] <= high]
    return {"id": vid, "title": meta.get("title"), "channel": meta.get("channel"), "url": meta.get("url"),
            "upload_date": meta.get("upload_date"), "duration_s": meta.get("duration_s"),
            "caption_source": meta.get("caption_source"), "window": window, "text": captions.format_transcript(blocks)}


# ---- parsers ------------------------------------------------------------

def register(subparsers):
    def cookies_opt(p):
        p.add_argument("--cookies-from-browser", metavar="BROWSER", help="use cookies of a browser where you are signed in (e.g. chrome, firefox)")

    p = subparsers.add_parser("list", help="list the videos of a channel or playlist (flat, no download; dates are approximate)")
    p.add_argument("url")
    p.add_argument("--match", action="append", default=[], metavar="WORD", help="keep titles with this word (repeat for any-of)")
    p.add_argument("--since", metavar="YYYY-MM-DD")
    p.add_argument("--min-minutes", type=float)
    p.add_argument("--max-minutes", type=float)
    p.add_argument("--limit", type=int, default=LIST_LIMIT,
                   help=f"max videos returned (default {LIST_LIMIT}, 0 = no limit); with filters the newest 4x this many are scanned. "
                        "The output says truncated: true when more may exist")
    p.add_argument("--include-shorts", action="store_true")
    cookies_opt(p)
    p.set_defaults(func=cmd_list)

    p = subparsers.add_parser("search", help="search YouTube for a theme")
    p.add_argument("query")
    p.add_argument("--limit", type=int, default=20)
    p.add_argument("--lang", metavar="XX", help="language of your audience (e.g. pt, en); echoed in the output, it does NOT filter the results")
    cookies_opt(p)
    p.set_defaults(func=cmd_search)

    p = subparsers.add_parser("fetch", help="download captions into the library (original language only)")
    p.add_argument("videos", nargs="+", metavar="ID_OR_URL")
    p.add_argument("--lang", metavar="XX", help="video language when YouTube does not say")
    p.add_argument("--local", choices=list(config.LOCAL_MODES), help="transcribe locally when there are no captions")
    p.add_argument("--pause", type=float, help="seconds between videos (default 2)")
    p.add_argument("--refresh", action="store_true", help="fetch again even if already in the library")
    cookies_opt(p)
    p.set_defaults(func=cmd_fetch.cmd_fetch)

    p = subparsers.add_parser("add-transcript", help="import a vtt, srt, json3 or '[m:ss] text' file as the transcript")
    p.add_argument("id", metavar="ID_OR_URL")
    p.add_argument("--file", required=True)
    cookies_opt(p)
    p.set_defaults(func=cmd_add_transcript)

    p = subparsers.add_parser("show", help="print the transcript of a library video, or a window of it")
    p.add_argument("id", metavar="ID_OR_URL")
    p.add_argument("--at", metavar="M:SS")
    p.add_argument("--window", type=float, default=60, help="seconds shown, centred on --at (default 60)")
    p.set_defaults(func=cmd_show)
