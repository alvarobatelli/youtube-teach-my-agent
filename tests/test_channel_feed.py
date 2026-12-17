import io
import urllib.error

import pytest

from ytma_lib import channel_feed as cf

CID = "UC" + "b" * 22
XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns:yt="http://www.youtube.com/xml/schemas/2015" xmlns="http://www.w3.org/2005/Atom">
  <title>Baker B</title>
  <author><name>Baker B</name><uri>https://www.youtube.com/channel/%s</uri></author>
  <entry><id>yt:video:AAAAAAAAAAA</id><yt:videoId>AAAAAAAAAAA</yt:videoId>
    <title>First</title><author><name>Baker B</name></author>
    <published>2026-07-01T10:00:00+00:00</published></entry>
  <entry><yt:videoId>bad</yt:videoId><title>Broken id</title></entry>
  <entry><yt:videoId>BBBBBBBBBBB</yt:videoId><title>Second</title>
    <published>2026-06-30T10:00:00+00:00</published></entry>
</feed>""" % CID.encode()


def http_error(code=404):
    return urllib.error.HTTPError("u", code, "x", {}, io.BytesIO(b""))


def test_uploads_feed_comes_first_and_drops_the_uc_prefix():
    (kind1, url1), (kind2, url2) = cf.feed_urls(CID)
    assert kind1 == "uploads" and url1.endswith("playlist_id=UULF" + "b" * 22)
    assert kind2 == "channel" and url2.endswith("channel_id=" + CID)
    with pytest.raises(ValueError):
        cf.feed_urls("not-a-channel")


def test_parse_reads_entries_and_the_channel_name():
    name, entries = cf.parse(XML)
    assert name == "Baker B"
    assert [(e["id"], e["title"], e["published"], e["channel"]) for e in entries] == [
        ("AAAAAAAAAAA", "First", "2026-07-01", "Baker B"),
        ("BBBBBBBBBBB", "Second", "2026-06-30", "Baker B")]


def test_read_uses_the_uploads_feed():
    seen = []

    def fetcher(url):
        seen.append(url)
        return XML

    name, entries, kind = cf.read(CID, fetcher)
    assert kind == "uploads" and len(entries) == 2 and len(seen) == 1 and "UULF" in seen[0]


def test_http_error_falls_back_to_the_channel_feed():
    seen = []

    def fetcher(url):
        seen.append(url)
        if "UULF" in url:
            raise http_error(404)
        return XML

    name, entries, kind = cf.read(CID, fetcher)
    assert kind == "channel" and len(seen) == 2 and name == "Baker B"


def test_http_error_on_both_feeds_raises():
    def fetcher(url):
        raise http_error(500)

    with pytest.raises(urllib.error.HTTPError):
        cf.read(CID, fetcher)


def test_other_failures_do_not_fall_back():
    seen = []

    def fetcher(url):
        seen.append(url)
        raise urllib.error.URLError("no network")

    with pytest.raises(urllib.error.URLError):
        cf.read(CID, fetcher)
    assert len(seen) == 1
