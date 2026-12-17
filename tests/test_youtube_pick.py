import xml.etree.ElementTree as ET

import pytest

from sources_helpers import entries, fixture_text
from ytma_lib import youtube


def translated(*langs):
    """Auto captions as YouTube lists them: many translated tracks."""
    return {lang: entries("json3", "vtt") for lang in langs}


def test_manual_track_in_video_language_wins():
    info = {"language": "en-US", "subtitles": {"en": entries("vtt", "json3"), "pt": entries("json3")},
            "automatic_captions": {**translated("en", "pt", "de"), "en-orig": entries("json3")}}
    pick = youtube.pick_caption_track(info)
    assert (pick["source"], pick["key"], pick["lang"]) == ("manual", "en", "en")


def test_orig_track_when_no_manual():
    info = {"language": "en-US", "subtitles": {},
            "automatic_captions": {**translated("en", "pt", "de"), "en-orig": entries("json3")}}
    pick = youtube.pick_caption_track(info)
    assert (pick["source"], pick["key"], pick["lang"]) == ("auto-orig", "en-orig", "en")


def test_dubbed_video_uses_only_the_video_language_orig():
    auto = {**translated("en", "pt", "de"), "en-orig": entries("json3"), "pt-orig": entries("json3"), "es-orig": entries("json3")}
    info = {"language": "pt-BR", "subtitles": {}, "automatic_captions": auto}
    assert youtube.pick_caption_track(info)["key"] == "pt-orig"
    assert youtube.pick_caption_track(info, lang="es")["key"] == "es-orig"


def test_plain_automatic_key_only_when_no_orig_exists():
    info = {"language": "en", "subtitles": {}, "automatic_captions": translated("en", "pt")}
    assert youtube.pick_caption_track(info)["key"] == "en"
    with_orig = {"language": "en", "subtitles": {}, "automatic_captions": {**translated("pt"), "pt-orig": entries("json3")}}
    assert youtube.pick_caption_track(with_orig) is None


def test_never_a_translated_track():
    info = {"language": "en", "subtitles": {"fr": entries("vtt")}, "automatic_captions": translated("fr", "de")}
    assert youtube.pick_caption_track(info) is None


def test_exact_regional_code_preferred_over_base():
    info = {"language": "pt-BR", "subtitles": {"pt": entries("vtt"), "pt-BR": entries("vtt")}, "automatic_captions": {}}
    assert youtube.pick_caption_track(info)["key"] == "pt-BR"
    info["language"] = "pt-PT"
    assert youtube.pick_caption_track(info)["key"] == "pt"


def test_live_chat_is_not_a_caption_track():
    info = {"language": "en", "subtitles": {"live_chat": entries("json3")}, "automatic_captions": {}}
    assert youtube.pick_caption_track(info) is None


def test_unknown_language_trusts_only_unambiguous_tracks():
    one_orig = {"subtitles": {}, "automatic_captions": {**translated("pt"), "en-orig": entries("json3")}}
    assert youtube.pick_caption_track(one_orig)["key"] == "en-orig"
    two_orig = {"subtitles": {}, "automatic_captions": {"en-orig": entries("json3"), "pt-orig": entries("json3")}}
    assert youtube.pick_caption_track(two_orig) is None
    conflict = {"subtitles": {"fr": entries("vtt")}, "automatic_captions": {"en-orig": entries("json3")}}
    assert youtube.pick_caption_track(conflict) is None
    assert youtube.pick_caption_track({"subtitles": {}, "automatic_captions": translated("en")}) is None


def test_lang_override_beats_info_language():
    info = {"language": "en", "subtitles": {"pt": entries("vtt")}, "automatic_captions": {}}
    assert youtube.pick_caption_track(info, lang="pt")["key"] == "pt"
    assert youtube.pick_caption_track(info) is None


def test_pick_format_prefers_json3_then_vtt_and_needs_url():
    assert youtube.pick_format(entries("vtt", "srv3", "json3"))["ext"] == "json3"
    assert youtube.pick_format(entries("srv3", "vtt"))["ext"] == "vtt"
    assert youtube.pick_format(entries("srv3", "ttml")) is None
    assert youtube.pick_format([{"ext": "json3"}]) is None


@pytest.mark.parametrize("message,kind", [
    ("ERROR: [youtube] abc: Sign in to confirm you’re not a bot", "blocked"),
    ("HTTP Error 429: Too Many Requests", "blocked"),
    ("HTTP Error 403: Forbidden", "blocked"),
    ("Video unavailable. This video is private", "unavailable"),
    ("This video has been removed by the uploader", "unavailable"),
    ("Join this channel to get access to members-only content", "unavailable"),
    ("[youtube] id403abc123: something odd", "error"),
    ("boom", "error"),
    ("Requested format is not available. Use --list-formats", "error"),
    ("<urlopen error [Errno 11001] getaddrinfo failed>", "error"),
    ("Temporary failure in name resolution", "error"),
    ("The read operation timed out", "error"),
    ("HTTP Error 503: Service Unavailable", "error"),
    ("Failed to decrypt with DPAPI", "error"),
    ("Could not copy Chrome cookie database", "error"),
    ("The uploader has not made this video available in your country", "unavailable"),
])
def test_classify_error(message, kind):
    assert youtube.classify_error(message) == kind


def test_video_id_of():
    vid = "dQw4w9WgXcQ"
    for ref in (vid, f"https://www.youtube.com/watch?v={vid}&t=5s", f"https://youtu.be/{vid}?si=x",
                f"youtube.com/shorts/{vid}", f"https://m.youtube.com/embed/{vid}"):
        assert youtube.video_id_of(ref) == vid
    for ref in ("", "short", "https://example.com/watch?v=" + vid, "https://evilyoutube.com/watch?v=" + vid,
                "https://www.youtube.com/@someone"):
        assert youtube.video_id_of(ref) is None


def test_listing_url_appends_videos_for_channels_only():
    assert youtube.listing_url("https://www.youtube.com/@someone") == "https://www.youtube.com/@someone/videos"
    assert youtube.listing_url("https://www.youtube.com/@someone/") == "https://www.youtube.com/@someone/videos"
    assert youtube.listing_url("https://www.youtube.com/@someone/streams") == "https://www.youtube.com/@someone/streams"
    assert youtube.listing_url("https://www.youtube.com/channel/UCaaaaaaaaaaaaaaaaaaaaaa").endswith("/videos")
    assert "list=PLabc" in youtube.listing_url("https://www.youtube.com/playlist?list=PLabc")
    for bad in ("https://example.com/@x", "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "https://www.youtube.com/channel"):
        with pytest.raises(youtube.YtError):
            youtube.listing_url(bad)


def test_video_from_info_normalizes_flat_and_full_entries():
    flat = {"id": "aaaaaaaaaaa", "title": "T", "uploader": "Chan", "duration": 61.0, "channel_id": "UC" + "a" * 22}
    video = youtube.video_from_info(flat)
    assert video == {"id": "aaaaaaaaaaa", "url": "https://www.youtube.com/watch?v=aaaaaaaaaaa", "title": "T",
                     "channel": "Chan", "channel_id": "UC" + "a" * 22, "upload_date": None, "duration_s": 61}
    full = youtube.video_from_info({"id": "aaaaaaaaaaa", "upload_date": "20261205", "channel": "C", "channel_id": "bad"})
    assert full["upload_date"] == "2026-12-05" and full["channel_id"] is None and full["duration_s"] is None


def test_parse_rss():
    items = youtube.parse_rss(fixture_text("rss.xml").encode("utf-8"))
    assert items == [{"id": "aaaaaaaaaaa", "title": "Newest video", "published": "2026-12-10"},
                     {"id": "bbbbbbbbbbb", "title": "Older video", "published": "2026-11-02"}]
    with pytest.raises(ET.ParseError):
        youtube.parse_rss(b"<not xml")


def test_rss_entries_rejects_bad_channel_id():
    with pytest.raises(youtube.YtError):
        youtube.rss_entries("../etc/passwd")


def test_parse_cookies():
    assert youtube.parse_cookies(None) is None
    assert youtube.parse_cookies("Chrome") == ("chrome",)
    assert youtube.parse_cookies("firefox:default") == ("firefox", "default")
    with pytest.raises(youtube.YtError):
        youtube.parse_cookies("chrome; rm")


STAMP = 1765324800  # 2025-12-10 00:00:00 UTC


def fake_extract(seen, entries):
    def extract(url, opts):
        seen.update(url=url, opts=opts)
        return {"title": "Chan", "channel": "Chan", "entries": entries}
    return extract


def test_listing_asks_for_approximate_dates_and_converts_them(monkeypatch):
    seen = {}
    flat = {"id": "aaaaaaaaaaa", "title": "T", "timestamp": STAMP, "duration": 600}
    monkeypatch.setattr(youtube, "_extract", fake_extract(seen, [flat, {"id": "bbbbbbbbbbb", "title": "No date"},
                                                                 {"id": "ccccccccccc", "upload_date": "20261201", "timestamp": STAMP}]))
    _, videos = youtube.list_source("https://www.youtube.com/@someone", limit=5)
    assert seen["opts"]["extractor_args"] == {"youtubetab": {"approximate_date": [""]}}
    assert (videos[0]["upload_date"], videos[0]["date_approx"]) == ("2025-12-10", True)
    assert videos[1]["upload_date"] is None and "date_approx" not in videos[1]
    assert videos[2]["upload_date"] == "2026-12-01" and "date_approx" not in videos[2]  # an exact date wins


def test_search_asks_for_approximate_dates_and_never_sends_lang(monkeypatch):
    seen = {}
    monkeypatch.setattr(youtube, "_extract", fake_extract(seen, [{"id": "aaaaaaaaaaa", "title": "T", "timestamp": STAMP}]))
    videos = youtube.search("sourdough", limit=3, lang="pt-BR")
    assert seen["url"] == "ytsearch3:sourdough"
    assert seen["opts"]["extractor_args"] == {"youtubetab": {"approximate_date": [""]}}
    assert "youtube" not in seen["opts"]["extractor_args"]  # --lang is metadata, not a YouTube setting
    assert videos[0]["upload_date"] == "2025-12-10" and videos[0]["date_approx"] is True


def test_full_info_with_a_timestamp_is_not_marked_approximate():
    video = youtube.video_from_info({"id": "aaaaaaaaaaa", "timestamp": STAMP})
    assert video["upload_date"] == "2025-12-10" and "date_approx" not in video


class FakeYdl:
    """Stands in for yt_dlp.YoutubeDL: records the options and feeds the logger."""

    def __init__(self, opts, info, warnings=(), body=b""):
        self.opts, self._info, self._warnings, self._body = opts, info, warnings, body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url, download=False):
        for message in self._warnings:
            self.opts["logger"].warning(message)
        return self._info

    def urlopen(self, url):
        body = self._body

        class Response:
            def read(self, size):
                return body
        return Response()


def patch_ydl(monkeypatch, info, warnings=(), body=b"", seen=None):
    def make(opts):
        if seen is not None:
            seen.update(opts)
        return FakeYdl(opts, info, warnings, body)
    monkeypatch.setattr(youtube, "make_ydl", make)


def test_captions_are_read_even_without_playable_formats(monkeypatch):
    seen = {}
    info = {"id": "aaaaaaaaaaa", "language": "en", "subtitles": {"en": entries("json3")}, "automatic_captions": {}, "formats": []}
    patch_ydl(monkeypatch, info, warnings=["WARNING: no formats"], body=b"{}", seen=seen)
    got = youtube.fetch_captions("aaaaaaaaaaa")
    assert seen["ignore_no_formats_error"] is True and seen["logger"] is not None
    assert got["track"]["key"] == "en" and got["fmt"] == "json3" and got["data"] == "{}" and got["po_token"] is False


def test_missing_po_token_is_reported_and_stays_quiet(monkeypatch, capsys):
    info = {"id": "aaaaaaaaaaa", "language": "en", "subtitles": {}, "automatic_captions": {}}
    warning = "\x1b[0;33mWARNING:\x1b[0m [youtube] aaaaaaaaaaa: There are missing subtitles languages because a PO Token was not provided"
    patch_ydl(monkeypatch, info, warnings=[warning])
    got = youtube.fetch_captions("aaaaaaaaaaa")
    assert got["track"] is None and got["po_token"] is True
    assert capsys.readouterr() == ("", "")  # warnings are captured, not printed
    patch_ydl(monkeypatch, info, warnings=["WARNING: something unrelated"])
    assert youtube.fetch_captions("aaaaaaaaaaa")["po_token"] is False


def test_unknown_language_uses_the_single_orig_track_then_lang():
    one_orig = {"subtitles": {}, "automatic_captions": {**translated("pt", "de"), "en-orig": entries("json3")}}
    assert youtube.pick_caption_track(one_orig)["key"] == "en-orig"
    assert youtube.pick_caption_track(one_orig, lang="pt")["key"] == "en-orig"  # YouTube's own mark beats the guess
    two_orig = {"subtitles": {}, "automatic_captions": {"en-orig": entries("json3"), "pt-orig": entries("json3")}}
    assert youtube.pick_caption_track(two_orig) is None  # neither: the caller reports no_captions and asks for --lang
    assert youtube.pick_caption_track(two_orig, lang="pt")["key"] == "pt-orig"
    wrong_manual = {"subtitles": {"fr": entries("vtt")}, "automatic_captions": {"en-orig": entries("json3")}}
    assert youtube.pick_caption_track(wrong_manual, lang="fr")["key"] == "fr"
    known = {"language": "pt", "subtitles": {}, "automatic_captions": {"en-orig": entries("json3")}}
    assert youtube.pick_caption_track(known) is None  # a known language is never overridden by the lone track


def test_channel_id_of_reads_the_url_without_network(monkeypatch):
    monkeypatch.setattr(youtube, "list_source", lambda *a, **k: pytest.fail("no network expected"))
    assert youtube.channel_id_of("https://www.youtube.com/channel/UC" + "b" * 22 + "/videos") == "UC" + "b" * 22
