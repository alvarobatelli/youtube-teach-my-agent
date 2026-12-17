import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
import synth_skill as syn  # noqa: E402

from ytma_lib import manifest as mf  # noqa: E402
from ytma_lib import newvideos as nv  # noqa: E402

CHANNEL_ID = "UC" + "b" * 22


def vid(n, title="A video", date="2026-07-01", dur=600):
    return {"id": f"{n:011d}".replace("0", "x"), "url": "u", "title": title, "channel": "Baker B",
            "channel_id": CHANNEL_ID, "upload_date": date, "duration_s": dur}


def rss(n, title="A video", date="2026-07-01"):
    return {"id": vid(n)["id"], "title": title, "published": date}


class FakeYT:
    def __init__(self, rss_entries=None, listing=None, search_hits=None, fail=()):
        self._rss, self._listing, self._search = rss_entries or [], listing or [], search_hits or []
        self.fail = set(fail)
        self.calls = []

    def _maybe_fail(self, what):
        self.calls.append(what)
        if what in self.fail:
            raise RuntimeError(f"{what} down")

    def channel_id_of(self, url):
        self._maybe_fail("channel_id_of")
        return CHANNEL_ID

    def feed(self, channel_id):
        self._maybe_fail("rss")
        return "Baker B", list(self._rss), "uploads"

    def list_source(self, url, limit=None, cookies=None):
        self._maybe_fail("list")
        return {"url": url}, list(self._listing)

    def search(self, query, limit=20, lang=None, cookies=None):
        self._maybe_fail("search")
        return list(self._search)


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    monkeypatch.setenv("YTMA_HOME", str(h))
    return h


def make_skill(home, sources, videos=None, exclude=None):
    root = syn.build_skill(home)
    data = syn.manifest_data(sources=sources, videos=videos or {}, name="demo-skill")
    if exclude is not None:
        data["scope"]["exclude"] = exclude
    mf.save(root, data)
    return root


def channel_source(**filters):
    return {"type": "channel", "url": "https://www.youtube.com/@bakerb", "channel_id": CHANNEL_ID,
            "filters": filters}


def patch(monkeypatch, fake):
    monkeypatch.setattr(nv, "_yt", lambda: fake)
    monkeypatch.setattr(nv, "_feed", fake.feed)
    return fake


def test_channel_uses_rss_and_skips_seen_videos(home, monkeypatch):
    fake = patch(monkeypatch, FakeYT(rss_entries=[rss(1), rss(2), rss(3)]))
    root = make_skill(home, [channel_source()],
                      videos={vid(1)["id"]: {"status": "used", "source": 0, "added": "2026-06-02"},
                              vid(2)["id"]: {"status": "rejected", "source": 0, "added": "2026-06-02"}})
    r = nv.new_for_skill(root)
    assert [c["id"] for c in r["candidates"]] == [vid(3)["id"]]
    assert r["sources"][0]["method"] == "rss" and r["sources"][0]["error"] is None
    assert "list" not in fake.calls
    c = r["candidates"][0]
    assert c["source"] == 0 and c["in_library"] is False and c["duration_s"] is None
    assert c["channel"] == "Baker B", "the channel name comes from the feed"
    assert r["totals"]["count"] == 1 and r["totals"]["unknown_duration"] == 1


def test_removed_sources_are_skipped_but_their_videos_stay_seen(home, monkeypatch):
    fake = patch(monkeypatch, FakeYT(rss_entries=[rss(1), rss(2)], search_hits=[vid(3)]))
    gone = {**channel_source(), "removed": True}
    theme = {"type": "theme", "query": "bread", "filters": {}}
    root = make_skill(home, [gone, theme],
                      videos={vid(1)["id"]: {"status": "used", "source": 0, "added": "2026-06-02"}})
    r = nv.new_for_skill(root)
    assert "rss" not in fake.calls and "list" not in fake.calls
    assert r["sources"][0]["method"].startswith("removed") and r["sources"][0]["candidates"] == 0
    assert [c["id"] for c in r["candidates"]] == [vid(3)["id"]]
    assert [c["source"] for c in r["candidates"]] == [1]  # indexes did not shift


def test_channel_with_all_15_unseen_completes_from_the_listing(home, monkeypatch):
    entries = [rss(n) for n in range(1, 16)]
    listing = [vid(n, date="2026-07-02") for n in range(1, 21)] + [vid(99, date="2025-01-01")]
    fake = patch(monkeypatch, FakeYT(rss_entries=entries, listing=listing))
    # one seen video from this source, published 2026-05-20 (library meta of VID_C)
    root = make_skill(home, [channel_source()],
                      videos={syn.VID_C: {"status": "used", "source": 0, "added": "2026-06-02"}})
    r = nv.new_for_skill(root)
    assert "list" in fake.calls
    assert r["sources"][0]["method"] == "list"
    ids = {c["id"] for c in r["candidates"]}
    assert len(ids) == 20 and vid(99)["id"] not in ids  # older than the newest seen video


def test_channel_with_14_entries_does_not_hit_the_listing(home, monkeypatch):
    fake = patch(monkeypatch, FakeYT(rss_entries=[rss(n) for n in range(1, 15)]))
    r = nv.new_for_skill(make_skill(home, [channel_source()]))
    assert len(r["candidates"]) == 14 and "list" not in fake.calls


def test_channel_without_stored_id_looks_it_up_and_falls_back_when_rss_fails(home, monkeypatch):
    src = {"type": "channel", "url": "https://www.youtube.com/@bakerb", "filters": {}}
    fake = patch(monkeypatch, FakeYT(listing=[vid(1)], fail={"rss"}))
    r = nv.new_for_skill(make_skill(home, [src]))
    assert "channel_id_of" in fake.calls and r["sources"][0]["method"] == "list"
    assert [c["id"] for c in r["candidates"]] == [vid(1)["id"]]


def test_playlist_and_theme(home, monkeypatch):
    patch(monkeypatch, FakeYT(listing=[vid(1), vid(2)], search_hits=[vid(2), vid(3)]))
    sources = [{"type": "playlist", "url": "https://www.youtube.com/playlist?list=PLx", "filters": {}},
               {"type": "theme", "query": "bread", "lang": "en", "filters": {}}]
    r = nv.new_for_skill(make_skill(home, sources))
    assert [c["id"] for c in r["candidates"]] == [vid(1)["id"], vid(2)["id"], vid(3)["id"]]
    assert [c["source"] for c in r["candidates"]] == [0, 0, 1]  # vid(2) is credited to the first source
    assert [s["method"] for s in r["sources"]] == ["list", "search"]


def test_video_sources_never_grow(home, monkeypatch):
    fake = patch(monkeypatch, FakeYT(listing=[vid(1)]))
    r = nv.new_for_skill(make_skill(home, [{"type": "video", "id": syn.VID_A}]))
    assert r["candidates"] == [] and fake.calls == []
    assert r["sources"][0]["method"].startswith("fixed list")


def test_filters_and_scope_exclude_apply_to_titles_only(home, monkeypatch):
    hits = [vid(1, "Sourdough basics", "2026-07-01", 900),
            vid(2, "Gluten Free Sourdough", "2026-07-01", 900),
            vid(3, "Pão de queijo", "2026-07-01", 900),
            vid(4, "Sourdough old", "2024-01-01", 900),
            vid(5, "Sourdough short", "2026-07-01", 60),
            vid(6, "Sourdough marathon", "2026-07-01", 7200),
            vid(7, "Sourdough unknown length", None, None)]
    patch(monkeypatch, FakeYT(search_hits=hits))
    source = {"type": "theme", "query": "bread", "filters": {"match": ["SOURDOUGH"], "since": "2025-01-01",
                                                              "min_minutes": 5, "max_minutes": 60}}
    r = nv.new_for_skill(make_skill(home, [source], exclude=["gluten free"]))
    assert [c["id"] for c in r["candidates"]] == [vid(1)["id"], vid(7)["id"]]
    assert r["sources"][0]["excluded"] == 5


def test_accents_do_not_matter_in_filters():
    kept, dropped = nv.apply_filters([{"id": "a", "title": "Pão caseiro"}, {"id": "b", "title": "Bolo"}],
                                     {"match": ["pao"]}, [])
    assert [v["id"] for v in kept] == ["a"] and dropped == 1


def test_one_failing_source_does_not_stop_the_others(home, monkeypatch):
    patch(monkeypatch, FakeYT(listing=[vid(1)], fail={"search"}))
    sources = [{"type": "playlist", "url": "u", "filters": {}},
               {"type": "theme", "query": "x", "filters": {}}]
    r = nv.new_for_skill(make_skill(home, sources))
    assert len(r["candidates"]) == 1
    assert r["sources"][1]["error"].startswith("RuntimeError") and r["sources"][0]["error"] is None
    assert "1 source failed" in nv.summary_line(r)


def test_in_library_flag(home, monkeypatch):
    patch(monkeypatch, FakeYT(search_hits=[{**vid(1), "id": syn.VID_C}]))
    r = nv.new_for_skill(make_skill(home, [{"type": "theme", "query": "x", "filters": {}}]))
    assert r["candidates"][0]["in_library"] is True


def test_invalid_manifest_is_refused(home, monkeypatch):
    patch(monkeypatch, FakeYT())
    root = make_skill(home, [])
    data = mf.load(root)
    data["version"] = "x"
    mf.save(root, data)
    with pytest.raises(mf.SkillError, match="invalid"):
        nv.new_for_skill(root)


def test_new_writes_nothing(home, monkeypatch):
    patch(monkeypatch, FakeYT(search_hits=[vid(1)]))
    root = make_skill(home, [{"type": "theme", "query": "x", "filters": {}}])

    def snapshot():
        return {p: p.read_bytes() for p in home.rglob("*") if p.is_file()}

    before = snapshot()
    nv.new_for_skill(root)
    assert snapshot() == before


def test_totals_and_summary(home):
    videos = [vid(1, dur=3600), vid(2, dur=1800), {**vid(3), "duration_s": None}]
    t = nv.totals(videos)
    assert t["count"] == 3 and t["hours"] == 1.5 and t["unknown_duration"] == 1
    assert t["est_tokens"] == round(3600 * 3.3) + 1500 + round(1800 * 3.3) + 1500 + round(900 * 3.3) + 1500
    line = nv.summary_line({"skill": "demo", "totals": t, "sources": []})
    assert line.startswith("3 new videos for demo, ~") and "unknown length" in line


def test_list_skill_dirs(home):
    syn.build_skill(home, "alpha")
    syn.build_skill(home, "beta")
    (home / "skills" / "not-a-skill").mkdir()
    assert [p.name for p in nv.list_skill_dirs()] == ["alpha", "beta"]
    assert json.loads((home / "skills" / "alpha" / "manifest.json").read_text(encoding="utf-8"))["name"] == "alpha"
