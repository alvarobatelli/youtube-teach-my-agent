"""Public channel feeds (Atom), used by ``ytma new``.

The long-form uploads feed (``playlist_id=UULF<channel id without UC>``) leaves out
Shorts. If YouTube answers it with an HTTP error, the plain channel feed is used
(it has Shorts; the filters and the agent drop them).
"""
from __future__ import annotations

import re
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
ATOM = "{http://www.w3.org/2005/Atom}"
YT = "{http://www.youtube.com/xml/schemas/2015}"
FEED = "https://www.youtube.com/feeds/videos.xml?"
MAX_BYTES = 2_000_000


def feed_urls(channel_id: str) -> list[tuple[str, str]]:
    """``[(kind, url)]``: the long-form uploads feed first, then the channel feed."""
    if not CHANNEL_ID_RE.match(channel_id or ""):
        raise ValueError(f"invalid channel id: {channel_id!r}")
    return [("uploads", f"{FEED}playlist_id=UULF{channel_id[2:]}"),
            ("channel", f"{FEED}channel_id={channel_id}")]


def parse(xml_bytes: bytes) -> tuple[str | None, list[dict]]:
    """Atom feed to ``(channel name, [{id, title, published (YYYY-MM-DD), channel}])``."""
    root = ET.fromstring(xml_bytes)
    feed_author = (root.findtext(f"{ATOM}author/{ATOM}name") or "").strip() or None
    out = []
    for entry in root.findall(f"{ATOM}entry"):
        vid = (entry.findtext(f"{YT}videoId") or "").strip()
        if not ID_RE.match(vid):
            continue
        author = (entry.findtext(f"{ATOM}author/{ATOM}name") or "").strip() or feed_author
        out.append({"id": vid, "title": entry.findtext(f"{ATOM}title"),
                    "published": (entry.findtext(f"{ATOM}published") or "")[:10] or None,
                    "channel": author})
    names = [e["channel"] for e in out if e["channel"]]
    return (feed_author or (names[0] if names else None)), out


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ytma)"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read(MAX_BYTES)


def read(channel_id: str, fetcher=fetch) -> tuple[str | None, list[dict], str]:
    """Latest uploads of a channel: ``(channel name, entries, feed kind)``.

    Falls back from the uploads feed to the channel feed only on an HTTP error.
    Any other failure (no network, bad XML) raises, so the caller can report it.
    """
    last: Exception | None = None
    for kind, url in feed_urls(channel_id):
        try:
            name, entries = parse(fetcher(url))
        except urllib.error.HTTPError as exc:
            last = exc
            continue
        return name, entries, kind
    raise last if last else RuntimeError("no feed")
