import json

import pytest

from ytma_lib import config, library


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("YTMA_HOME", str(tmp_path / "ytma"))
    return tmp_path / "ytma"


def test_home_defaults_and_env(monkeypatch, tmp_path):
    monkeypatch.delenv("YTMA_HOME")
    assert config.home().name == ".youtube-teach-my-agent"
    monkeypatch.setenv("YTMA_HOME", str(tmp_path / "x"))
    assert config.library_dir() == tmp_path / "x" / "library"
    assert config.skills_dir() == tmp_path / "x" / "skills"
    assert config.history_dir() == tmp_path / "x" / "history"


def test_load_config_defaults_and_overrides(home):
    assert config.load_config() == config.DEFAULTS
    home.mkdir(parents=True)
    (home / "config.json").write_text(json.dumps({"cookies_from_browser": "chrome", "local": "auto", "pause_s": 0.5}))
    assert config.load_config() == {"cookies_from_browser": "chrome", "local": "auto", "pause_s": 0.5}
    (home / "config.json").write_text(json.dumps({"local": "bogus", "pause_s": -1, "cookies_from_browser": 3}))
    assert config.load_config() == config.DEFAULTS
    (home / "config.json").write_text("{not json")
    assert config.load_config() == config.DEFAULTS


def test_is_writable(home, tmp_path):
    assert config.is_writable(home)
    blocker = tmp_path / "file"
    blocker.write_text("x")
    assert not config.is_writable(blocker / "sub")


def test_video_dir_rejects_path_tricks():
    for bad in ("../../etc", "short", "a" * 12, "", None, "abc/defghij"):
        with pytest.raises(ValueError):
            library.video_dir(bad)
    assert library.video_dir("aaaaaaaaaaa").name == "aaaaaaaaaaa"


def test_write_and_read_video():
    vid = "aaaaaaaaaaa"
    assert not library.has_video(vid)
    assert library.read_meta(vid) is None and library.read_transcript(vid) is None
    library.write_video(vid, {"id": vid, "title": "Olá, mundo"}, "[0:00] olá\n")
    assert library.has_video(vid)
    assert library.read_meta(vid) == {"id": vid, "title": "Olá, mundo"}
    assert library.read_transcript(vid) == "[0:00] olá\n"
    assert library.list_ids() == [vid]
    raw = (library.video_dir(vid) / "meta.json").read_text(encoding="utf-8")
    assert "Olá" in raw  # not ascii-escaped


def test_half_written_entry_is_not_in_the_library():
    vid = "bbbbbbbbbbb"
    library.write_transcript(vid, "[0:00] x\n")
    assert not library.has_video(vid)
    assert library.list_ids() == []


def test_notes_roundtrip_and_overwrite():
    vid = "ccccccccccc"
    assert library.read_note(vid) is None
    library.write_note(vid, "first")
    library.write_note(vid, "second")
    assert library.read_note(vid) == "second"
    assert not [p for p in library.video_dir(vid).iterdir() if p.name.startswith(".tmp-")]


def test_broken_meta_reads_as_none():
    vid = "ddddddddddd"
    library.write_video(vid, {"id": vid}, "[0:00] x\n")
    (library.video_dir(vid) / "meta.json").write_text("[1, 2]")
    assert library.read_meta(vid) is None
    (library.video_dir(vid) / "meta.json").write_text("{oops")
    assert library.read_meta(vid) is None
