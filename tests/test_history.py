import datetime
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
import synth_skill as syn  # noqa: E402

from ytma_lib import history as hs  # noqa: E402
from ytma_lib import manifest as mf  # noqa: E402

START = datetime.datetime(2026, 12, 17, 10, 0, 0)


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    monkeypatch.setenv("YTMA_HOME", str(h))
    return h


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """A fake clock that moves one second per call: no sleeping, same result every run."""
    state = {"t": START}

    def now():
        t = state["t"]
        state["t"] = t + datetime.timedelta(seconds=1)
        return t

    monkeypatch.setattr(hs, "_now", now)
    return state


@pytest.fixture
def skill(home):
    return syn.build_skill(home)


def edit(skill, text, version=None):
    (skill / "gaps.md").write_text(text, encoding="utf-8")
    if version:
        data = mf.load(skill)
        data["version"] = version
        mf.save(skill, data)


def test_snapshot_copies_the_whole_skill(skill, home):
    dest = hs.snapshot(skill)
    assert dest.parent == home / "history" / "demo-skill"
    assert dest.name == "20261217-100000-000000__1.0.0"
    assert (dest / "SKILL.md").read_text(encoding="utf-8") == (skill / "SKILL.md").read_text(encoding="utf-8")
    assert (dest / "topics" / "starters.md").is_file()


def test_two_snapshots_in_the_same_microsecond_get_consecutive_stamps(skill, monkeypatch):
    monkeypatch.setattr(hs, "_now", lambda: START)
    a, b = hs.snapshot(skill), hs.snapshot(skill)
    assert a.name == "20261217-100000-000000__1.0.0"
    assert b.name == "20261217-100000-000001__1.0.0"
    assert [i["snapshot"] for i in hs.history(skill)] == [a.name, b.name]


def test_history_lists_oldest_first_with_versions(skill):
    hs.snapshot(skill)
    edit(skill, "# gaps v2\n", version="1.1.0")
    hs.snapshot(skill)
    items = hs.history(skill)
    assert [i["version"] for i in items] == ["1.0.0", "1.1.0"]
    assert [i["created"] for i in items] == ["2026-12-17T10:00:00", "2026-12-17T10:00:01"]
    assert all(i["kind"] == "snapshot" for i in items)
    assert hs.history(Path("nowhere") / "unknown") == []


def test_order_does_not_depend_on_the_listing_order(skill, monkeypatch):
    for v in ("1.0.0", "1.0.1", "1.0.2", "1.0.3"):
        edit(skill, f"# {v}\n", version=v)
        hs.snapshot(skill)
    real = Path.iterdir
    monkeypatch.setattr(Path, "iterdir", lambda self: iter(sorted(real(self), reverse=True)))
    assert [i["version"] for i in hs.history(skill)] == ["1.0.0", "1.0.1", "1.0.2", "1.0.3"]
    edit(skill, "# later\n", version="9.9.9")
    assert hs.undo(skill)["version"] == "1.0.3"  # the newest snapshot is the one restored
    assert hs.history(skill)[-1]["kind"] == "undone"  # and it is filed last


def test_undo_restores_previous_and_keeps_current(skill):
    original = (skill / "gaps.md").read_text(encoding="utf-8")
    hs.snapshot(skill)
    edit(skill, "# gaps edited\n", version="1.1.0")
    result = hs.undo(skill)
    assert (skill / "gaps.md").read_text(encoding="utf-8") == original
    assert mf.load(skill)["version"] == "1.0.0"
    assert result["restored"].endswith("__1.0.0")
    kinds = {i["snapshot"]: i["kind"] for i in hs.history(skill)}
    undone = [n for n, k in kinds.items() if k == "undone"]
    assert len(undone) == 1 and undone[0] == result["undone_saved"]
    assert undone[0].endswith("__1.1.0__undone")
    saved = Path(next(i["path"] for i in hs.history(skill) if i["kind"] == "undone"))
    assert (saved / "gaps.md").read_text(encoding="utf-8") == "# gaps edited\n"
    assert json.loads((saved / "manifest.json").read_text(encoding="utf-8"))["version"] == "1.1.0"
    assert not [p for p in skill.parent.iterdir() if ".ytma-" in p.name]


def test_second_undo_goes_further_back(skill):
    hs.snapshot(skill)                       # v1.0.0
    edit(skill, "# v2\n", version="1.1.0")
    hs.snapshot(skill)                       # v1.1.0
    edit(skill, "# v3\n", version="1.2.0")
    assert hs.undo(skill)["version"] == "1.1.0"
    assert (skill / "gaps.md").read_text(encoding="utf-8") == "# v2\n"
    assert hs.undo(skill)["version"] == "1.0.0"
    with pytest.raises(mf.SkillError):
        hs.undo(skill)


def test_undo_without_snapshot_fails_and_changes_nothing(skill):
    before = (skill / "SKILL.md").read_text(encoding="utf-8")
    with pytest.raises(mf.SkillError):
        hs.undo(skill)
    assert (skill / "SKILL.md").read_text(encoding="utf-8") == before
    assert hs.history(skill) == []


def test_undo_failing_to_copy_keeps_the_current_skill(skill, monkeypatch):
    hs.snapshot(skill)
    edit(skill, "# precious\n", version="1.1.0")

    def boom(*a, **k):
        raise OSError("disk full")

    monkeypatch.setattr(hs.shutil, "copytree", boom)
    with pytest.raises(mf.SkillError, match="could not restore"):
        hs.undo(skill)
    assert (skill / "gaps.md").read_text(encoding="utf-8") == "# precious\n"
    assert [i["kind"] for i in hs.history(skill)] == ["snapshot"]
    assert not [p for p in skill.parent.iterdir() if ".ytma-" in p.name]


def test_undo_failing_to_move_the_copy_in_puts_the_current_skill_back(skill, monkeypatch):
    hs.snapshot(skill)
    edit(skill, "# precious\n", version="1.1.0")
    real = Path.rename

    def flaky(self, target):
        if self.name.endswith(".ytma-restore"):
            raise OSError("locked")
        return real(self, target)

    monkeypatch.setattr(Path, "rename", flaky)
    with pytest.raises(mf.SkillError, match="could not restore"):
        hs.undo(skill)
    monkeypatch.setattr(Path, "rename", real)
    assert (skill / "gaps.md").read_text(encoding="utf-8") == "# precious\n"
    assert mf.load(skill)["version"] == "1.1.0"
    assert [i["kind"] for i in hs.history(skill)] == ["snapshot"]
    assert not [p for p in skill.parent.iterdir() if ".ytma-" in p.name]


def test_snapshot_of_a_skill_without_manifest_uses_folder_name(tmp_path, monkeypatch):
    monkeypatch.setenv("YTMA_HOME", str(tmp_path / "home"))
    folder = tmp_path / "loose"
    folder.mkdir()
    (folder / "SKILL.md").write_text("x", encoding="utf-8")
    dest = hs.snapshot(folder)
    assert dest.parent.name == "loose" and dest.name.endswith("__0.0.0")


@pytest.mark.parametrize("bad", ["../../evil", "..", "a/b", "a\\b", "has space", ".hidden"])
def test_unsafe_manifest_names_are_refused(skill, home, tmp_path, bad):
    data = mf.load(skill)
    data["name"] = bad
    mf.save(skill, data)
    for fn in (hs.snapshot, hs.undo, hs.history):
        with pytest.raises(mf.SkillError, match="unsafe skill name"):
            fn(skill)
    assert not (home / "history").exists()
    assert not (tmp_path / "evil").exists()


def test_unsafe_folder_name_without_manifest_is_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("YTMA_HOME", str(tmp_path / "home"))
    folder = tmp_path / "has space"
    folder.mkdir()
    (folder / "SKILL.md").write_text("x", encoding="utf-8")
    with pytest.raises(mf.SkillError, match="unsafe skill name"):
        hs.snapshot(folder)
    assert not (tmp_path / "home" / "history").exists()


@pytest.mark.parametrize("bad", ["../../x", "1.0.0/../..", "1.0", "1.0.0\\x", "latest", 7, "1.0.0-"])
def test_unsafe_versions_are_refused(skill, home, bad):
    data = mf.load(skill)
    data["version"] = bad
    mf.save(skill, data)
    with pytest.raises(mf.SkillError, match="unsafe version"):
        hs.snapshot(skill)
    assert not list((home / "history").glob("**/*"))
    edit(skill, "x")
    with pytest.raises(mf.SkillError, match="unsafe version"):
        hs.undo(skill)
    assert (skill / "gaps.md").read_text(encoding="utf-8") == "x"


def test_prerelease_versions_are_fine(skill):
    data = mf.load(skill)
    data["version"] = "2.0.0-beta.1"
    mf.save(skill, data)
    assert hs.snapshot(skill).name.endswith("__2.0.0-beta.1")
    assert hs.history(skill)[0]["version"] == "2.0.0-beta.1"
