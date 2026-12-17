"""YouTube access through yt-dlp (imported lazily) plus pure helpers.

Public API used by other modules: info, list_source, search, rss_entries,
channel_id_of, video_id_of, pick_caption_track, fetch_captions, YtError.
"""
import re
from datetime import datetime, timezone
from urllib.parse import parse_qs, urlparse

from .feeds import parse_rss, rss_entries  # noqa: F401  (re-exported)
from .tracks import pick_caption_track, pick_format, video_language  # noqa: F401  (re-exported)
from .ytcommon import ANSI_RE, CHANNEL_ID_RE, ID_RE, YtError, classify_error, wrap_error  # noqa: F401  (re-exported)

MIN_YTDLP = "2026.12.12"
# Flat listings carry no upload date; this makes yt-dlp add an approximate `timestamp`.
DATE_ARGS = {"extractor_args": {"youtubetab": {"approximate_date": [""]}}}
_wrap = wrap_error


# ---- ids and urls -------------------------------------------------------

def _is_youtube_host(host):
    return host == "youtube.com" or host.endswith(".youtube.com")


def video_id_of(ref):
    """11-char id from an id or a YouTube watch/short/embed/youtu.be link; else None."""
    ref = (ref or "").strip()
    if ID_RE.match(ref):
        return ref
    parsed = urlparse(ref if "://" in ref else "https://" + ref)
    host = (parsed.hostname or "").lower()
    parts = [p for p in parsed.path.split("/") if p]
    if host == "youtu.be" and parts:
        cand = parts[0]
    elif _is_youtube_host(host) and parsed.path == "/watch":
        cand = parse_qs(parsed.query).get("v", [""])[0]
    elif _is_youtube_host(host) and len(parts) == 2 and parts[0] in ("shorts", "embed", "live", "v"):
        cand = parts[1]
    else:
        return None
    return cand if ID_RE.match(cand) else None


def video_url(video_id):
    return f"https://www.youtube.com/watch?v={video_id}"


def source_kind(url):
    parsed = urlparse(url)
    if "list" in parse_qs(parsed.query) or parsed.path.startswith("/playlist"):
        return "playlist"
    return "channel"


def listing_url(url):
    """Channel urls get /videos appended so yt-dlp lists uploads, not tabs."""
    parsed = urlparse(url if "://" in url else "https://" + url)
    if not _is_youtube_host((parsed.hostname or "").lower()):
        raise YtError("error", "not a YouTube channel or playlist link")
    if source_kind(url) == "playlist":
        return parsed.geturl()
    parts = [p for p in parsed.path.split("/") if p]
    first = parts[0] if parts else ""
    need = 1 if first.startswith("@") else 2 if first in ("channel", "c", "user") else 0
    if not need or len(parts) < need:
        raise YtError("error", "not a YouTube channel or playlist link")
    if len(parts) == need:
        parts.append("videos")
    return parsed._replace(path="/" + "/".join(parts), query="", fragment="").geturl()


def parse_cookies(spec):
    """'chrome' or 'chrome:Profile 1' -> tuple for yt-dlp, or None."""
    if not spec:
        return None
    browser, _, profile = str(spec).partition(":")
    browser = browser.strip().lower()
    if not re.match(r"^[a-z0-9]+$", browser):
        raise YtError("error", f"invalid browser for cookies: {spec!r}")
    return (browser, profile.strip()) if profile.strip() else (browser,)


# ---- yt-dlp plumbing ----------------------------------------------------

def base_opts(cookies=None, **extra):
    opts = {"quiet": True, "no_warnings": True, "no_color": True, "noprogress": True,
            "skip_download": True, "socket_timeout": 30, "retries": 2}
    ck = parse_cookies(cookies)
    if ck:
        opts["cookiesfrombrowser"] = ck
    opts.update(extra)
    return opts


def make_ydl(opts):
    try:
        import yt_dlp
    except ImportError as exc:
        raise YtError("error", 'yt-dlp is not installed: python -m pip install -U "yt-dlp>=2026.12.12"') from exc
    return yt_dlp.YoutubeDL(opts)


def _extract(url, opts):
    try:
        with make_ydl(opts) as ydl:
            return ydl.extract_info(url, download=False)
    except YtError:
        raise
    except Exception as exc:  # yt-dlp raises several error types
        raise _wrap(exc) from exc


# ---- normalizing --------------------------------------------------------

def _date(entry, flat=False):
    """(YYYY-MM-DD or None, approximate). Only a flat listing's timestamp is approximate."""
    raw = entry.get("upload_date")
    if isinstance(raw, str) and re.match(r"^\d{8}$", raw):
        return f"{raw[:4]}-{raw[4:6]}-{raw[6:]}", False
    stamp = entry.get("timestamp")
    if isinstance(stamp, (int, float)) and not isinstance(stamp, bool):
        return datetime.fromtimestamp(stamp, timezone.utc).strftime("%Y-%m-%d"), flat
    return None, False


def _duration(entry):
    value = entry.get("duration")
    return int(value) if isinstance(value, (int, float)) else None


def video_from_info(entry, defaults=None, flat=False):
    """yt-dlp info or flat entry -> {id, url, title, channel, channel_id, upload_date, duration_s}.

    A flat entry whose date came from the approximate timestamp also has "date_approx": true.
    """
    defaults = defaults or {}
    vid = entry.get("id") or ""
    cid = entry.get("channel_id") or defaults.get("channel_id")
    date, approx = _date(entry, flat)
    video = {
        "id": vid,
        "url": video_url(vid),
        "title": entry.get("title"),
        "channel": entry.get("channel") or entry.get("uploader") or defaults.get("channel"),
        "channel_id": cid if cid and CHANNEL_ID_RE.match(cid) else None,
        "upload_date": date,
        "duration_s": _duration(entry),
    }
    if approx:
        video["date_approx"] = True
    return video


def _flat_videos(entries, defaults):
    out = []
    for entry in entries or []:
        if not isinstance(entry, dict):
            continue
        if entry.get("entries") is not None:  # nested tab/playlist: one level down
            out.extend(_flat_videos(entry["entries"], defaults))
        elif ID_RE.match(entry.get("id") or ""):
            out.append(video_from_info(entry, defaults, flat=True))
    return out


# ---- public: listing and search -----------------------------------------

def info(url_or_id, cookies=None):
    """Full yt-dlp info dict for one video (no download)."""
    vid = video_id_of(url_or_id)
    if not vid:
        raise YtError("error", f"not a YouTube video link or id: {url_or_id!r}")
    return _extract(video_url(vid), base_opts(cookies, ignore_no_formats_error=True))


def list_source(url, limit=None, cookies=None):
    """Channel or playlist -> (source, videos), newest first, flat listing with approximate dates."""
    kind = source_kind(url)
    opts = base_opts(cookies, extract_flat="in_playlist", **DATE_ARGS)
    if limit:
        opts["playlistend"] = int(limit)
    meta = _extract(listing_url(url), opts)
    name = meta.get("channel") or meta.get("uploader") or meta.get("title")
    cid = meta.get("channel_id") or meta.get("uploader_id")
    cid = cid if cid and CHANNEL_ID_RE.match(cid) else None
    source = {"type": kind, "url": url, "title": meta.get("title") or name}
    if kind == "playlist":
        source.update(playlist_id=meta.get("id"), channel=name)
    else:
        source.update(channel=name, channel_id=cid)
    videos = _flat_videos(meta.get("entries"), {"channel": name if kind == "channel" else None, "channel_id": cid if kind == "channel" else None})
    if limit:
        videos = videos[:limit]
    return source, videos


def search(query, limit=20, lang=None, cookies=None):
    """YouTube search (ytsearchN) -> list of videos.

    `lang` is accepted for callers that keep it as metadata, but it is not sent to
    YouTube: it only changed the interface language and did not filter results.
    """
    query = (query or "").strip()
    if not query:
        raise YtError("error", "empty search query")
    count = max(1, min(int(limit or 20), 100))
    meta = _extract(f"ytsearch{count}:{query}", base_opts(cookies, extract_flat="in_playlist", **DATE_ARGS))
    return _flat_videos(meta.get("entries"), {})[:count]


def channel_id_of(url):
    """UC... id of a channel link (from the url when present, else from yt-dlp)."""
    match = re.search(r"/channel/(UC[A-Za-z0-9_-]{22})", url)
    if match:
        return match.group(1)
    source, videos = list_source(url, limit=1)
    cid = source.get("channel_id") or next((v["channel_id"] for v in videos if v.get("channel_id")), None)
    if not cid:
        raise YtError("error", "could not find the channel id for this link")
    return cid


# ---- captions -----------------------------------------------------------

class _Warnings:
    """yt-dlp logger that keeps warnings and errors instead of printing them."""

    def __init__(self):
        self.items = []

    def debug(self, message):
        pass

    info = debug

    def warning(self, message):
        self.items.append(ANSI_RE.sub("", str(message)).strip())

    error = warning


def _po_token_skipped(warnings):
    """True when yt-dlp said it skipped something for a missing PO token."""
    return any("po token" in w.lower() or "po_token" in w.lower() for w in warnings)


def fetch_captions(ref, lang=None, cookies=None):
    """One yt-dlp session: video info, chosen track, caption text.

    Returns {info, track, fmt, data, po_token}; track/fmt/data are None when the
    video has no usable original-language captions, and po_token is True when
    yt-dlp reported skipping captions for a missing PO token (cookies may help).
    Formats are not needed, so a video with no playable format still gives captions.
    Raises YtError.
    """
    vid = video_id_of(ref)
    if not vid:
        raise YtError("error", f"not a YouTube video link or id: {ref!r}")
    seen = _Warnings()
    try:
        with make_ydl(base_opts(cookies, ignore_no_formats_error=True, logger=seen)) as ydl:
            meta = ydl.extract_info(video_url(vid), download=False)
            track = pick_caption_track(meta, lang)
            entry = pick_format(track["entries"]) if track else None
            if not entry:
                return {"info": meta, "track": None, "fmt": None, "data": None, "po_token": _po_token_skipped(seen.items)}
            raw = ydl.urlopen(entry["url"]).read(20_000_000)
    except YtError:
        raise
    except Exception as exc:
        raise _wrap(exc) from exc
    return {"info": meta, "track": track, "fmt": entry["ext"], "data": raw.decode("utf-8-sig", errors="replace"),
            "po_token": False}
