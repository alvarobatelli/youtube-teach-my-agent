import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
import synth_skill as syn  # noqa: E402

from ytma_lib import cli  # noqa: E402
from ytma_lib import newvideos as nv  # noqa: E402


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    monkeypatch.setenv("YTMA_HOME", str(h))
    fake = tmp_path / "fake-home"
    fake.mkdir()
    monkeypatch.setenv("HOME", str(fake))
    monkeypatch.setenv("USERPROFILE", str(fake))
    syn.build_skill(h)
    return h


def run(capsys, *argv):
    code = cli.main(list(argv))
    out, err = capsys.readouterr()
    return code, (json.loads(out) if out.strip() else None), err


def test_verify_ok_and_sample(home, capsys):
    code, out, err = run(capsys, "verify", "demo-skill", "--sample", "2", "--seed", "1",
                         "--stale-months", "600")
    assert code == 0 and out["ok"] is True and len(out["sample"]) == 2
    assert "0 error(s)" in err


def test_verify_failure_exits_1(home, capsys):
    (home / "skills" / "demo-skill" / "gaps.md").unlink()
    code, out, _ = run(capsys, "verify", str(home / "skills" / "demo-skill"))
    assert code == 1 and out["ok"] is False and out["errors"][0]["code"] == "missing-file"


def test_unknown_skill_is_a_clean_error(home, capsys):
    code, out, err = run(capsys, "verify", "ghost")
    assert code == 1 and out["ok"] is False and "ghost" in err


def test_snapshot_history_undo_flow(home, capsys):
    code, snap, _ = run(capsys, "snapshot", "demo-skill")
    assert code == 0 and snap["snapshot"].endswith("__1.0.0")
    (home / "skills" / "demo-skill" / "gaps.md").write_text("changed", encoding="utf-8")
    code, hist, _ = run(capsys, "history", "demo-skill")
    assert code == 0 and len(hist["snapshots"]) == 1
    code, undone, _ = run(capsys, "undo", "demo-skill")
    assert code == 0 and undone["restored"] == snap["snapshot"]
    assert (home / "skills" / "demo-skill" / "gaps.md").read_text(encoding="utf-8") == "# gaps\n"
    # the restored snapshot is used up and the undone copy is not a restore point
    code, out, err = run(capsys, "undo", "demo-skill")
    assert code == 1 and out["ok"] is False and "no snapshot" in err


def test_install_commands(home, capsys, tmp_path):
    code, out, _ = run(capsys, "install", "demo-skill", "--agent", "claude")
    assert code == 0 and out["tested"] is True
    assert (tmp_path / "fake-home" / ".claude" / "skills" / "demo-skill" / "SKILL.md").is_file()
    code, out, err = run(capsys, "install", "demo-skill", "--agent", "claude")
    assert code == 1 and "--force" in err
    code, out, err = run(capsys, "install", "demo-skill", "--agent", "codex", "--force")
    assert code == 0 and out["tested"] is False and "not been tested" in err


def test_install_says_what_it_left_out(home, capsys):
    (home / "skills" / "demo-skill" / "notes.txt").write_text("x", encoding="utf-8")
    code, out, err = run(capsys, "install", "demo-skill", "--agent", "claude")
    assert code == 0 and out["skipped"] == ["notes.txt"] and "not copied" in err and "notes.txt" in err


def test_unsafe_names_stop_snapshot_and_undo_with_exit_1(home, capsys):
    path = home / "skills" / "demo-skill" / "manifest.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["name"] = "../../evil"
    path.write_text(json.dumps(data), encoding="utf-8")
    for command in ("snapshot", "undo", "history"):
        code, out, err = run(capsys, command, "demo-skill")
        assert code == 1 and out["ok"] is False and "unsafe skill name" in err, command
    assert not (home / "history").exists()


def test_new_needs_exactly_one_target(home, capsys):
    assert run(capsys, "new")[0] == 2
    assert run(capsys, "new", "demo-skill", "--all")[0] == 2


def test_new_single_and_all(home, capsys, monkeypatch):
    monkeypatch.setattr(nv, "_yt", lambda: object())
    monkeypatch.setattr(nv, "_feed", lambda cid: (
        "Baker B", [{"id": "abcdefghijk", "title": "Fresh", "published": "2026-07-01"}], "uploads"))
    code, out, err = run(capsys, "new", "demo-skill")
    assert code == 0 and out["totals"]["count"] == 1
    assert out["candidates"][0]["id"] == "abcdefghijk"
    assert "1 new video for demo-skill" in err
    syn.build_skill(home, "second")
    code, out, err = run(capsys, "new", "--all")
    assert code == 0 and [s["skill"] for s in out["skills"]] == ["demo-skill", "second"]
