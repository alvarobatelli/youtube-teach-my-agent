import json

import pytest

from ytma_lib import cli, cmd_fetch, library, youtube

A, B, C, D, E = "aaaaaaaaaaa", "bbbbbbbbbbb", "ccccccccccc", "ddddddddddd", "eeeeeeeeeee"


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("YTMA_HOME", str(tmp_path / "ytma"))
    monkeypatch.setattr(cmd_fetch.time, "sleep", lambda s: None)
    for name in ("list_source", "search", "fetch_captions"):
        monkeypatch.setattr(youtube, name, lambda *a, _n=name, **k: pytest.fail(f"unexpected network call: {_n}"))


def run(capsys, *argv):
    code = cli.main(list(argv))
    out = capsys.readouterr()
    return code, (json.loads(out.out) if out.out.strip() else None), out.err


def fake_info(durations, calls=None):
    def info(ref, cookies=None):
        if calls is not None:
            calls.append(ref)
        value = durations[ref]
        if isinstance(value, youtube.YtError):
            raise value
        return {"id": ref, "title": f"Title {ref[0]}", "channel": "Chan", "duration": value, "upload_date": "20261201"}

    return info


def in_library(vid, seconds=600, note=False):
    library.write_video(vid, {"id": vid, "title": f"Lib {vid[0]}", "channel": "Lib Chan", "duration_s": seconds}, "[0:00] x\n")
    if note:
        library.write_note(vid, "# note\n")


def test_shape_totals_and_waves(capsys, monkeypatch):
    monkeypatch.setattr(youtube, "info", fake_info({A: 3600, B: 1800, C: None}))
    code, out, _ = run(capsys, "estimate", A, f"https://youtu.be/{B}", C, "--wave-size", "2")
    assert code == 0 and out["ok"] is True
    first = out["videos"][0]
    assert set(first) == {"id", "title", "channel", "duration_s", "status", "in_library", "has_note"}
    assert first["duration_s"] == 3600 and first["status"] == "ok" and first["in_library"] is False and first["has_note"] is False
    assert out["waves"] == [[A, B], [C]] and out["done"] == []
    assert out["totals"] == {"count": 3, "hours": 1.5, "est_tokens": round(3600 * 3.3) + round(1800 * 3.3) + 4500}


def test_default_wave_size_is_20(capsys, monkeypatch):
    ids = [f"{i:011d}" for i in range(45)]
    monkeypatch.setattr(youtube, "info", fake_info({i: 60 for i in ids}))
    _, out, _ = run(capsys, "estimate", *ids)
    assert [len(w) for w in out["waves"]] == [20, 20, 5] and out["waves"][0][0] == ids[0]
    assert run(capsys, "estimate", A, "--wave-size", "0")[0] == 2


def test_videos_with_a_note_are_done_and_cost_nothing(capsys, monkeypatch):
    in_library(A, 3600, note=True)
    in_library(B, 1800)
    calls = []
    monkeypatch.setattr(youtube, "info", fake_info({C: 600}, calls))
    code, out, _ = run(capsys, "estimate", A, B, C)
    assert code == 0 and calls == [C]  # library videos never touch the network
    assert out["done"] == [A] and out["waves"] == [[B, C]]
    by_id = {v["id"]: v for v in out["videos"]}
    assert by_id[A]["has_note"] is True and by_id[A]["in_library"] is True and by_id[A]["title"] == "Lib a"
    assert by_id[B]["has_note"] is False and by_id[B]["in_library"] is True and by_id[B]["duration_s"] == 1800
    assert by_id[C]["in_library"] is False
    assert out["totals"] == {"count": 2, "hours": round((1800 + 600) / 3600, 1),
                             "est_tokens": round(1800 * 3.3) + round(600 * 3.3) + 3000}


def test_all_done_means_no_waves(capsys):
    in_library(A, note=True)
    code, out, _ = run(capsys, "estimate", A)
    assert code == 0 and out["waves"] == [] and out["done"] == [A]
    assert out["totals"] == {"count": 0, "hours": 0.0, "est_tokens": 0}


def test_unavailable_and_invalid_refs_are_left_out_of_waves(capsys, monkeypatch):
    monkeypatch.setattr(youtube, "info", fake_info({A: youtube.YtError("unavailable", "Private video"), B: 600}))
    code, out, _ = run(capsys, "estimate", "nope", A, B, B)
    assert code == 0  # unavailable is not something to retry
    assert [v["status"] for v in out["videos"]] == ["unavailable", "unavailable", "ok"]  # B once
    assert out["waves"] == [[B]] and out["summary"] == {"unavailable": 2, "ok": 1}
    assert out["videos"][1]["hint"] and out["totals"]["count"] == 1


def test_error_is_reported_and_exits_1(capsys, monkeypatch):
    monkeypatch.setattr(youtube, "info", fake_info({A: youtube.YtError("error", "timed out"), B: 600}))
    code, out, _ = run(capsys, "estimate", A, B)
    assert code == 1 and out["ok"] is False and out["videos"][0]["status"] == "error"
    assert "timed out" in out["videos"][0]["hint"] and out["waves"] == [[B]]


def test_stops_after_three_blocks_in_a_row(capsys, monkeypatch):
    blocked = youtube.YtError("blocked", "HTTP Error 429")
    calls = []
    monkeypatch.setattr(youtube, "info", fake_info({A: blocked, B: blocked, C: blocked, D: 600, E: 600}, calls))
    code, out, _ = run(capsys, "estimate", A, B, C, D, E)
    assert code == 1 and calls == [A, B, C]  # D and E are not asked
    assert [v["status"] for v in out["videos"]] == ["blocked"] * 5
    assert "cookies-from-browser" in out["videos"][0]["hint"] and "Skipped" in out["videos"][4]["hint"]
    assert out["waves"] == []


def test_a_success_resets_the_block_count(capsys, monkeypatch):
    blocked = youtube.YtError("blocked", "HTTP Error 429")
    calls = []
    monkeypatch.setattr(youtube, "info", fake_info({A: blocked, B: blocked, C: 600, D: blocked, E: 600}, calls))
    _, out, _ = run(capsys, "estimate", A, B, C, D, E)
    assert calls == [A, B, C, D, E] and out["waves"] == [[C, E]]


def test_from_file_and_cookies_and_pause(capsys, monkeypatch, tmp_path):
    listing = tmp_path / "list.txt"
    listing.write_text(f"# my list\n\nhttps://www.youtube.com/watch?v={A}\n{B}\n", encoding="utf-8")
    seen, sleeps = [], []
    monkeypatch.setattr(cmd_fetch.time, "sleep", sleeps.append)

    def info(ref, cookies=None):
        seen.append(cookies)
        return {"id": ref, "title": "T", "channel": "C", "duration": 60}

    monkeypatch.setattr(youtube, "info", info)
    code, out, _ = run(capsys, "estimate", C, "--from-file", str(listing), "--cookies-from-browser", "firefox", "--pause", "3")
    assert code == 0 and out["waves"] == [[C, A, B]] and seen == ["firefox"] * 3
    assert sleeps == [3, 3]  # between network calls, not after the last one
    assert run(capsys, "estimate", "--from-file", str(tmp_path / "missing.txt"))[0] == 1
    assert run(capsys, "estimate")[0] == 2
