"""A channel's public Atom feed (the 15 latest uploads). youtube.py re-exports both functions."""
import urllib.request
import xml.etree.ElementTree as ET

from .ytcommon import CHANNEL_ID_RE, ID_RE, YtError

ATOM = "{http://www.w3.org/2005/Atom}"
YT = "{http://www.youtube.com/xml/schemas/2015}"


def parse_rss(xml_bytes):
    """Atom feed -> [{id, title, published (YYYY-MM-DD)}]."""
    root = ET.fromstring(xml_bytes)
    out = []
    for entry in root.findall(f"{ATOM}entry"):
        vid = (entry.findtext(f"{YT}videoId") or "").strip()
        if ID_RE.match(vid):
            out.append({"id": vid, "title": entry.findtext(f"{ATOM}title"),
                        "published": (entry.findtext(f"{ATOM}published") or "")[:10] or None})
    return out


def rss_entries(channel_id):
    """The 15 latest uploads of a channel from its public feed."""
    if not CHANNEL_ID_RE.match(channel_id or ""):
        raise YtError("error", f"invalid channel id: {channel_id!r}")
    url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (ytma)"})
        with urllib.request.urlopen(request, timeout=20) as response:
            return parse_rss(response.read(2_000_000))
    except (OSError, ET.ParseError) as exc:
        raise YtError("error", f"could not read the channel feed: {exc}") from exc
