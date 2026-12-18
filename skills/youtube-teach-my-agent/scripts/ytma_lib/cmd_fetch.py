"""The fetch command: captions (or local transcription) into the library, one result per video."""
import time
from datetime import datetime, timezone

from . import captions, config, estimate, library, transcribe, youtube
from .cli import log

MAX_BLOCKED_IN_A_ROW = 3
HINTS = {
    "blocked": "YouTube is limiting requests. Wait and retry, raise --pause, pass --cookies-from-browser <browser> "
               '(a browser where you are signed in to YouTube), or update yt-dlp: python -m pip install -U "yt-dlp>=2026.12.12"',
    "unavailable": "The video is private, removed, members-only, region-locked or age-restricted",
    "no_captions": "No usable captions in the video language. Rerun with --local auto (needs ffmpeg and onnx-asr: run ytma with the "
                   "local_run prefix that setup-check prints), or get a transcript yourself and import it: add-transcript <id> --file <path>",
    "error": "Retry later (this is not a sign that the video is gone). If it keeps failing, update yt-dlp",
}
PO_TOKEN_HINT = ("YouTube withheld the captions of this video (a PO token is missing). Retry with "
                 "--cookies-from-browser <browser> (a browser where you are signed in to YouTube). ")


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _meta_for(info, lang, source, caption_lang, blocks):
    meta = youtube.video_from_info(info)
    meta.update(language=youtube.video_language(info, lang), license=info.get("license"),
                caption_source=source, caption_lang=caption_lang, fetched_at=now_iso(),
                words=captions.count_words(blocks))
    return meta


def _result(vid, status, **extra):
    base = {"id": vid, "title": None, "status": status, "caption_source": None, "words": 0,
            "est_tokens": 0, "hint": HINTS.get(status)}
    base.update(extra)
    return base


def _error(vid, message, title=None):
    return _result(vid, "error", title=title, hint=f"{str(message)[:300]}. {HINTS['error']}")


def _from_yt_error(vid, exc, title=None):
    """blocked and unavailable keep their meaning; anything else is an error to retry."""
    if exc.kind in ("blocked", "unavailable"):
        return _result(vid, exc.kind, title=title)
    return _error(vid, exc.message, title)


def _from_cache(vid):
    meta = library.read_meta(vid) or {}
    return _result(vid, "ok", title=meta.get("title"), caption_source=meta.get("caption_source"), hint=None,
                   words=meta.get("words") or 0, cached=True,
                   est_tokens=estimate.est_tokens(meta.get("duration_s"), meta.get("words")))


def _local(vid, info, lang, mode, cookies, got):
    """Local transcription for a video without captions: (blocks, source, caption_lang) or a result."""
    title = info.get("title")
    language = youtube.video_language(info, lang)
    if mode == "off" or not mode:
        hint = (PO_TOKEN_HINT if got.get("po_token") else "") + HINTS["no_captions"]
        hint += "" if language else ". The video language is unknown: pass --lang xx"
        return _result(vid, "no_captions", title=title, hint=hint)
    try:
        blocks, source = transcribe.transcribe_video(vid, language, mode, cookies)
    except transcribe.TranscribeFailed as exc:
        return _error(vid, f"Local transcription failed: {exc}", title)
    except transcribe.TranscribeError as exc:
        return _result(vid, "no_captions", title=title, hint=f"Local transcription failed: {exc}")
    except youtube.YtError as exc:
        return _from_yt_error(vid, exc, title)
    except Exception as exc:  # never lose the rest of the batch
        return _error(vid, f"Local transcription failed: {type(exc).__name__}: {exc}", title)
    return blocks, source, language


def _fetch_one(vid, lang, cookies, mode, refresh):
    """Returns (result, used_network)."""
    if not refresh and library.has_video(vid):
        return _from_cache(vid), False
    try:
        got = youtube.fetch_captions(vid, lang=lang, cookies=cookies)
    except youtube.YtError as exc:
        return _from_yt_error(vid, exc), True
    info, track = got["info"], got["track"]
    blocks, source, caption_lang = None, None, None
    if got["data"]:
        try:
            blocks = captions.blocks_from_text(got["data"], got["fmt"])
            source, caption_lang = track["source"], track["lang"]
        except ValueError:
            blocks = None
    if not blocks:
        outcome = _local(vid, info, lang, mode, cookies, got)
        if isinstance(outcome, dict):
            return outcome, True
        blocks, source, caption_lang = outcome
    meta = _meta_for(info, lang, source, caption_lang, blocks)
    library.write_video(vid, meta, captions.format_transcript(blocks))
    return _result(vid, "ok", title=info.get("title"), caption_source=source, words=meta["words"], hint=None,
                   est_tokens=estimate.est_tokens(meta["duration_s"], meta["words"])), True


def cmd_fetch(args):
    cfg = config.load_config()
    mode = args.local or cfg["local"]
    pause = cfg["pause_s"] if args.pause is None else args.pause
    cookies = getattr(args, "cookies_from_browser", None) or cfg["cookies_from_browser"]
    ids, results = [], []
    for ref in args.videos:
        vid = youtube.video_id_of(ref)
        if vid is None:
            results.append(_result(ref, "unavailable", hint="Not a YouTube video link or 11-character id"))
        elif vid not in ids:
            ids.append(vid)
    blocked_run = 0
    for index, vid in enumerate(ids):
        if blocked_run >= MAX_BLOCKED_IN_A_ROW:
            results.append(_result(vid, "blocked", hint="Skipped after repeated blocks. " + HINTS["blocked"]))
            continue
        try:
            result, used_network = _fetch_one(vid, args.lang, cookies, mode, args.refresh)
        except Exception as exc:  # one bad video must not hide the others or the JSON
            result, used_network = _error(vid, f"{type(exc).__name__}: {exc}"), True
        results.append(result)
        log(f"{vid}: {result['status']}")
        blocked_run = blocked_run + 1 if result["status"] == "blocked" else 0
        if used_network and pause and index < len(ids) - 1:
            time.sleep(pause)
    summary = {}
    for result in results:
        summary[result["status"]] = summary.get(result["status"], 0) + 1
    return {"ok": all(r["status"] == "ok" for r in results), "results": results, "summary": summary,
            "est_tokens": sum(r["est_tokens"] for r in results)}
