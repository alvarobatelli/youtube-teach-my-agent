import json

import pytest

from sources_helpers import entries, fixture_text, video
from ytma_lib import captions, cli, cmd_fetch, cmd_sources, library, transcribe, youtube

VID = "aaaaaaaaaaa"


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("YTMA_HOME", str(tmp_path / "ytma"))
    monkeypatch.setattr(cmd_fetch.time, "sleep", lambda s: None)
    for name in ("list_source", "search", "info", "fetch_captions"):
        monkeypatch.setattr(youtube, name, lambda *a, _n=name, **k: pytest.fail(f"unexpected network call: {_n}"))


def run(capsys, *argv):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, (json.loads(out.out) if out.out.strip() else None), out.err


def info_for(vid=VID, **extra):
    base = {"id": vid, "title": "Lesson", "channel": "Chan", "channel_id": "UC" + "a" * 22, "upload_date": "20261201",
            "duration": 600, "language": "en", "license": "Standard YouTube License"}
    base.update(extra)
    return base


def captions_result(vid=VID, fmt="json3", data=None):
    track = {"key": "en", "lang": "en", "source": "manual", "entries": entries(fmt)}
    return {"info": info_for(vid), "track": track, "fmt": fmt, "data": data or fixture_text("sample.json3")}


def test_filter_videos_rules():
    videos = [video("aaaaaaaaaaa", "Python Básico", 600, "2026-01-10"), video("bbbbbbbbbbb", "Cooking tips", 600, "2026-06-01"),
              video("ccccccccccc", "Python short", 45, "2026-06-02"), video("ddddddddddd", "python deep dive", 7200, None),
              video("eeeeeeeeeee", "Sem duração", None, "2026-07-01")]
    ids = lambda **kw: [v["id"] for v in cmd_sources.filter_videos(videos, **kw)]
    assert ids() == ["a" * 11, "b" * 11, "d" * 11, "e" * 11]  # shorts out by default
    assert ids(include_shorts=True)[2] == "c" * 11
    assert ids(match=["PYTHON"]) == ["a" * 11, "d" * 11]
    assert ids(match=["basico", "cooking"]) == ["a" * 11, "b" * 11]  # accent and case blind, any-of
    assert ids(since="2026-05-01") == ["b" * 11, "d" * 11, "e" * 11]  # undated is kept
    assert ids(min_minutes=60) == ["d" * 11, "e" * 11]
    assert ids(max_minutes=20) == ["a" * 11, "b" * 11, "e" * 11]


def test_list_command(capsys, monkeypatch):
    seen = {}
    library.write_video("bbbbbbbbbbb", {"id": "bbbbbbbbbbb"}, "[0:00] x\n")

    def fake(url, limit=None, cookies=None):
        seen.update(url=url, limit=limit)
        return {"type": "channel", "url": url, "title": "Chan"}, [video("aaaaaaaaaaa", "Intro", 3600), video("bbbbbbbbbbb", "Part two", 1800, None)]

    monkeypatch.setattr(youtube, "list_source", fake)
    code, out, _ = run(capsys, "list", "https://www.youtube.com/@x", "--limit", "5")
    assert code == 0 and seen["limit"] == 5
    assert [v["in_library"] for v in out["videos"]] == [False, True]
    assert out["totals"] == {"count": 2, "hours": 1.5, "est_tokens": round(3600 * 3.3) + round(1800 * 3.3) + 3000}
    assert out["undated"] == 1 and out["source"]["type"] == "channel"
    assert out["truncated"] is False and out["limit"] == 5
    run(capsys, "list", "https://www.youtube.com/@x", "--limit", "5", "--match", "intro")
    assert seen["limit"] == 20  # filtering scans more than the limit


def test_list_default_limit_is_100_and_says_when_truncated(capsys, monkeypatch):
    seen = {}

    def fake(url, limit=None, cookies=None):
        seen["limit"] = limit
        count = limit if limit else 7
        return {"type": "channel", "url": url, "title": "Chan"}, [video(f"{i:011d}", f"Video {i}", 600) for i in range(count)]

    monkeypatch.setattr(youtube, "list_source", fake)
    code, out, _ = run(capsys, "list", "https://www.youtube.com/@x")
    assert code == 0 and seen["limit"] == 100 and out["limit"] == 100
    assert len(out["videos"]) == 100 and out["truncated"] is True  # the listing reached its cap
    _, out, _ = run(capsys, "list", "https://www.youtube.com/@x", "--limit", "10", "--match", "video")
    assert seen["limit"] == 40 and len(out["videos"]) == 10 and out["truncated"] is True  # 40 matched, 10 shown
    _, out, _ = run(capsys, "list", "https://www.youtube.com/@x", "--limit", "0")
    assert seen["limit"] is None and len(out["videos"]) == 7 and out["truncated"] is False and out["limit"] is None
    assert run(capsys, "list", "https://www.youtube.com/@x", "--limit", "-1")[0] == 2


def test_list_validates_and_reports_failures(capsys, monkeypatch):
    code, _, err = run(capsys, "list", "https://www.youtube.com/@x", "--since", "yesterday")
    assert code == 2 and "YYYY-MM-DD" in err

    def blocked(*a, **k):
        raise youtube.YtError("blocked", "HTTP Error 429")

    monkeypatch.setattr(youtube, "list_source", blocked)
    code, out, err = run(capsys, "list", "https://www.youtube.com/@x")
    assert code == 1 and out["ok"] is False and "cookies-from-browser" in out["error"]


def test_search_command(capsys, monkeypatch):
    seen = {}
    monkeypatch.setattr(youtube, "search", lambda q, limit=20, lang=None, cookies=None: seen.update(lang=lang) or [video("aaaaaaaaaaa", q, 300)])
    code, out, _ = run(capsys, "search", "fast cars", "--limit", "3", "--lang", "pt")
    assert code == 0 and out["query"] == "fast cars" and out["videos"][0]["channel"] == "Some Channel"
    assert out["totals"]["count"] == 1
    assert out["lang"] == "pt" and seen["lang"] is None  # echoed for the agent, never sent to YouTube
    assert run(capsys, "search", "fast cars")[1]["lang"] is None


def test_fetch_writes_the_library(capsys, monkeypatch):
    monkeypatch.setattr(youtube, "fetch_captions", lambda ref, lang=None, cookies=None: captions_result())
    code, out, _ = run(capsys, "fetch", f"https://youtu.be/{VID}")
    assert code == 0 and out["ok"] is True
    result = out["results"][0]
    assert result["status"] == "ok" and result["caption_source"] == "manual" and result["words"] > 10
    meta = library.read_meta(VID)
    assert meta["title"] == "Lesson" and meta["upload_date"] == "2026-12-01" and meta["duration_s"] == 600
    assert meta["language"] == "en" and meta["caption_lang"] == "en" and meta["license"] == "Standard YouTube License"
    assert meta["words"] == result["words"] and meta["fetched_at"].endswith("Z")
    assert library.read_transcript(VID).startswith("[0:00] Hello and welcome")


def test_fetch_skips_cached_unless_refresh(capsys, monkeypatch):
    calls = []
    monkeypatch.setattr(youtube, "fetch_captions", lambda ref, lang=None, cookies=None: calls.append(ref) or captions_result())
    run(capsys, "fetch", VID)
    _, out, _ = run(capsys, "fetch", VID, VID)
    assert out["results"][0]["cached"] is True and len(out["results"]) == 1 and len(calls) == 1
    run(capsys, "fetch", VID, "--refresh")
    assert len(calls) == 2


def test_fetch_failure_statuses(capsys, monkeypatch):
    def fake(ref, lang=None, cookies=None):
        if ref.startswith("b"):
            raise youtube.YtError("unavailable", "Video unavailable")
        if ref.startswith("c"):
            return {"info": info_for(ref, language=None), "track": None, "fmt": None, "data": None}
        raise youtube.YtError("blocked", "HTTP Error 429")

    monkeypatch.setattr(youtube, "fetch_captions", fake)
    code, out, _ = run(capsys, "fetch", "hello", "bbbbbbbbbbb", "ccccccccccc", "ddddddddddd")
    statuses = {r["id"]: r["status"] for r in out["results"]}
    assert code == 1 and out["ok"] is False
    assert statuses == {"hello": "unavailable", "bbbbbbbbbbb": "unavailable", "ccccccccccc": "no_captions", "ddddddddddd": "blocked"}
    no_caps = next(r for r in out["results"] if r["status"] == "no_captions")
    assert "--local" in no_caps["hint"] and "add-transcript" in no_caps["hint"] and "--lang" in no_caps["hint"]
    assert not library.has_video("ccccccccccc")  # nothing half-saved


@pytest.mark.parametrize("message", [
    "Temporary failure in name resolution", "The read operation timed out", "Requested format is not available",
    "Failed to decrypt with DPAPI", "something nobody has seen before"])
def test_unrecognized_errors_are_errors_not_unavailable(capsys, monkeypatch, message):
    def fake(ref, lang=None, cookies=None):
        raise youtube._wrap(RuntimeError(f"ERROR: [youtube] {ref}: {message}"))

    monkeypatch.setattr(youtube, "fetch_captions", fake)
    code, out, _ = run(capsys, "fetch", VID)
    result = out["results"][0]
    assert code == 1 and result["status"] == "error" and out["summary"] == {"error": 1}
    assert message in result["hint"] and "Retry later" in result["hint"]


def test_only_real_blocks_are_unavailable(capsys, monkeypatch):
    kinds = iter(["Video unavailable. This video is private", "Join this channel to get access to members-only content"])

    def fake(ref, lang=None, cookies=None):
        raise youtube._wrap(RuntimeError(next(kinds)))

    monkeypatch.setattr(youtube, "fetch_captions", fake)
    _, out, _ = run(capsys, "fetch", VID, "bbbbbbbbbbb")
    assert [r["status"] for r in out["results"]] == ["unavailable", "unavailable"]


def test_missing_po_token_is_no_captions_with_a_cookies_hint(capsys, monkeypatch):
    monkeypatch.setattr(youtube, "fetch_captions", lambda ref, lang=None, cookies=None: {
        "info": info_for(ref), "track": None, "fmt": None, "data": None, "po_token": True})
    code, out, _ = run(capsys, "fetch", VID)
    result = out["results"][0]
    assert code == 1 and result["status"] == "no_captions"
    assert "--cookies-from-browser" in result["hint"] and "--local" in result["hint"]


def test_local_transcription_runtime_failures_are_per_video_errors(capsys, monkeypatch):
    monkeypatch.setattr(youtube, "fetch_captions", lambda ref, lang=None, cookies=None: {
        "info": info_for(ref, language="pt"), "track": None, "fmt": None, "data": None})

    def fake_local(vid, lang, mode, cookies=None):
        if vid.startswith("a"):
            raise transcribe.TranscribeFailed("ffmpeg failed: bad input")
        if vid.startswith("b"):
            raise OSError("disk full")
        return [(0, "olá mundo")], "local-parakeet"

    monkeypatch.setattr(cmd_fetch.transcribe, "transcribe_video", fake_local)
    code, out, _ = run(capsys, "fetch", VID, "bbbbbbbbbbb", "ccccccccccc", "--local", "auto")
    statuses = [r["status"] for r in out["results"]]
    assert code == 1 and statuses == ["error", "error", "ok"]  # the batch went on and the JSON came out
    assert "ffmpeg failed" in out["results"][0]["hint"] and "disk full" in out["results"][1]["hint"]


def test_one_crashing_video_does_not_hide_the_others(capsys, monkeypatch):
    def fake(ref, lang=None, cookies=None):
        if ref.startswith("a"):
            raise RuntimeError("boom")
        return captions_result(ref)

    monkeypatch.setattr(youtube, "fetch_captions", fake)
    code, out, _ = run(capsys, "fetch", VID, "bbbbbbbbbbb")
    assert [r["status"] for r in out["results"]] == ["error", "ok"] and "boom" in out["results"][0]["hint"]


def test_fetch_stops_after_repeated_blocks(capsys, monkeypatch):
    calls = []

    def blocked(ref, lang=None, cookies=None):
        calls.append(ref)
        raise youtube.YtError("blocked", "Sign in to confirm you're not a bot")

    monkeypatch.setattr(youtube, "fetch_captions", blocked)
    ids = [c * 11 for c in "abcdef"]
    _, out, _ = run(capsys, "fetch", *ids)
    assert len(calls) == 3 and [r["status"] for r in out["results"]] == ["blocked"] * 6
    assert "Skipped" in out["results"][-1]["hint"]


def test_fetch_local_fallback(capsys, monkeypatch):
    monkeypatch.setattr(youtube, "fetch_captions", lambda ref, lang=None, cookies=None: {"info": info_for(ref, language="pt"), "track": None, "fmt": None, "data": None})
    seen = {}

    def fake_local(vid, lang, mode, cookies=None):
        seen.update(lang=lang, mode=mode)
        return [(0, "olá mundo")], "local-parakeet"

    monkeypatch.setattr(cmd_fetch.transcribe, "transcribe_video", fake_local)
    code, out, _ = run(capsys, "fetch", VID, "--local", "auto")
    assert code == 0 and seen == {"lang": "pt", "mode": "auto"}
    assert out["results"][0]["caption_source"] == "local-parakeet"
    assert library.read_meta(VID)["caption_source"] == "local-parakeet"

    def failing(*a, **k):
        raise transcribe.TranscribeError("ffmpeg not found on PATH")

    monkeypatch.setattr(cmd_fetch.transcribe, "transcribe_video", failing)
    code, out, _ = run(capsys, "fetch", "bbbbbbbbbbb", "--local", "auto")
    assert code == 1 and out["results"][0]["status"] == "no_captions" and "ffmpeg" in out["results"][0]["hint"]


def test_fetch_uses_config_defaults(capsys, monkeypatch, tmp_path):
    (tmp_path / "ytma").mkdir()
    (tmp_path / "ytma" / "config.json").write_text(json.dumps({"cookies_from_browser": "firefox", "pause_s": 7}))
    seen, slept = {}, []
    monkeypatch.setattr(cmd_fetch.time, "sleep", slept.append)
    monkeypatch.setattr(youtube, "fetch_captions", lambda ref, lang=None, cookies=None: seen.update(cookies=cookies) or captions_result(ref))
    run(capsys, "fetch", VID, "bbbbbbbbbbb")
    assert seen["cookies"] == "firefox" and slept == [7]


def test_add_transcript_for_a_known_video(capsys, tmp_path):
    library.write_video(VID, {"id": VID, "title": "Lesson", "duration_s": 600, "language": "en"}, "[0:00] old\n")
    srt = tmp_path / "t.srt"
    srt.write_text(fixture_text("sample.srt"), encoding="utf-8")
    code, out, _ = run(capsys, "add-transcript", VID, "--file", str(srt))
    assert code == 0 and out["caption_source"] == "imported" and out["details_complete"] is True
    assert library.read_meta(VID)["caption_source"] == "imported" and library.read_meta(VID)["title"] == "Lesson"
    assert "[1:01:05] An hour later." in library.read_transcript(VID)


def test_add_transcript_for_a_new_video_reads_details_or_falls_back(capsys, monkeypatch, tmp_path):
    txt = tmp_path / "t.txt"
    txt.write_text("[0:00] pasted by hand\n[0:31] second block\n", encoding="utf-8")
    monkeypatch.setattr(youtube, "info", lambda ref, cookies=None: info_for(ref))
    code, out, _ = run(capsys, "add-transcript", VID, "--file", str(txt))
    assert code == 0 and out["title"] == "Lesson" and library.read_meta(VID)["duration_s"] == 600

    def blocked(*a, **k):
        raise youtube.YtError("blocked", "HTTP Error 429")

    monkeypatch.setattr(youtube, "info", blocked)
    code, out, err = run(capsys, "add-transcript", "bbbbbbbbbbb", "--file", str(txt))
    assert code == 0 and out["details_complete"] is False and "warning" in err
    assert library.read_meta("bbbbbbbbbbb")["title"] is None


def test_add_transcript_errors(capsys, tmp_path):
    code, out, _ = run(capsys, "add-transcript", VID, "--file", str(tmp_path / "missing.vtt"))
    assert code == 1 and "not found" in out["error"]
    junk = tmp_path / "junk.txt"
    junk.write_text("no timestamps at all", encoding="utf-8")
    code, out, _ = run(capsys, "add-transcript", VID, "--file", str(junk))
    assert code == 1 and "unknown transcript format" in out["error"]
    code, _, _ = run(capsys, "add-transcript", "nope", "--file", str(junk))
    assert code == 2


def test_show_whole_and_window(capsys):
    text = captions.format_transcript([(0, "zero"), (30, "thirty"), (60, "sixty"), (90, "ninety"), (120, "onetwenty")])
    library.write_video(VID, {"id": VID, "title": "Lesson", "url": "u", "duration_s": 150}, text)
    code, out, _ = run(capsys, "show", VID)
    assert code == 0 and out["window"] is None and out["text"] == text
    code, out, _ = run(capsys, "show", VID, "--at", "1:35", "--window", "30")
    assert out["window"] == ["1:20", "1:50"]
    assert out["text"] == "[1:00] sixty\n[1:30] ninety\n"  # the 1:00 block still covers 1:20
    code, out, _ = run(capsys, "show", VID, "--at", "0:00", "--window", "20")
    assert out["text"] == "[0:00] zero\n"
    assert run(capsys, "show", VID, "--at", "xx")[0] == 2
    assert run(capsys, "show", "bbbbbbbbbbb")[0] == 1


def test_setup_check_reports_each_dependency(capsys):
    code, out, _ = run(capsys, "setup-check")
    names = {c["name"]: c for c in out["checks"]}
    assert set(names) == {"python", "yt-dlp", "data-folder", "ffmpeg", "onnx-asr"}
    assert names["python"]["ok"] and names["data-folder"]["ok"]
    assert names["ffmpeg"]["required"] is False and names["yt-dlp"]["required"] is True
    assert (code == 0) == out["ok"]


def test_version_comparison():
    from ytma_lib import setup_check
    assert setup_check.version_ok("2026.12.12") and setup_check.version_ok("2026.12.12.232748") and setup_check.version_ok("2027.1.3")
    assert not setup_check.version_ok("2026.12.11") and not setup_check.version_ok("2025.12.30") and not setup_check.version_ok(None)


def test_cli_without_command_exits_2(capsys):
    assert cli.main([]) == 2
    with pytest.raises(SystemExit) as exc:
        cli.main(["no-such-command"])
    assert exc.value.code == 2
