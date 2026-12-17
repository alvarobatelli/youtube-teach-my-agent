import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
import synth_skill as syn  # noqa: E402

from ytma_lib import manifest as mf  # noqa: E402


@pytest.fixture
def home(tmp_path, monkeypatch):
    h = tmp_path / "home"
    monkeypatch.setenv("YTMA_HOME", str(h))
    return h


def test_valid_manifest_has_no_problems():
    assert mf.validate(syn.manifest_data()) == []


@pytest.mark.parametrize("change, fragment", [
    (lambda d: d.update(schema=2), "schema"),
    (lambda d: d.update(name="has space"), "name"),
    (lambda d: d.update(name="../evil"), "name"),
    (lambda d: d.update(version="1.0"), "version"),
    (lambda d: d.update(version="1.0.0/../x"), "version"),
    (lambda d: d.update(version="1.0.0-"), "version"),
    (lambda d: d.update(language=""), "language"),
    (lambda d: d.update(scope={"include": []}), "scope.exclude"),
    (lambda d: d.update(sources="x"), "sources must be a list"),
    (lambda d: d["sources"].append({"type": "podcast"}), "type"),
    (lambda d: d["sources"].append({"type": "video", "id": "short"}), "11-character"),
    (lambda d: d["sources"].append({"type": "theme", "query": " "}), "query"),
    (lambda d: d["sources"].append({"type": "playlist"}), "url"),
    (lambda d: d["sources"].append({"type": "playlist", "url": "u", "filters": {"bogus": 1}}), "unknown key"),
    (lambda d: d["sources"].append({"type": "playlist", "url": "u", "filters": {"since": "June"}}), "since"),
    (lambda d: d["videos"].update({"bad": {"status": "used"}}), "11-character"),
    (lambda d: d["videos"].update({"DDDDDDDDDDD": {"status": "maybe"}}), "status"),
    (lambda d: d["videos"].update({"DDDDDDDDDDD": {"status": "used", "source": 9}}), "source"),
    (lambda d: d["videos"].update({"DDDDDDDDDDD": {"status": "used", "added": "yesterday"}}), "added"),
    (lambda d: d.update(removed_sources=[]), "removed_sources"),
    (lambda d: d["sources"][0].update(removed="yes"), "removed must be"),
    (lambda d: d.pop("made_with"), "made_with"),
])
def test_invalid_manifests_are_reported(change, fragment):
    data = copy.deepcopy(syn.manifest_data())
    change(data)
    problems = mf.validate(data)
    assert problems, "expected a problem"
    assert any(fragment in p for p in problems), problems


def test_validate_rejects_non_object():
    assert mf.validate([]) == ["manifest must be a JSON object"]


def test_seen_rejected_and_removed_ids():
    data = syn.manifest_data()
    data["videos"]["DDDDDDDDDDD"] = {"status": "rejected", "source": 1, "added": "2026-06-03"}
    assert mf.seen_ids(data) == {syn.VID_A, syn.VID_B, "DDDDDDDDDDD"}
    assert mf.rejected_ids(data) == {"DDDDDDDDDDD"}
    assert mf.removed_video_ids(data) == set()


def test_removed_flag_keeps_the_source_in_place():
    data = syn.manifest_data()
    data["sources"][0]["removed"] = True          # video source A
    data["sources"][1]["removed"] = True          # channel that supplied B
    data["videos"]["DDDDDDDDDDD"] = {"status": "used", "source": 1, "added": "2026-06-03"}
    data["videos"]["EEEEEEEEEEE"] = {"status": "used", "source": None, "added": "2026-06-03"}
    assert mf.validate(data) == []
    assert len(data["sources"]) == 2              # nothing moved: indexes stay valid
    assert mf.removed_video_ids(data) == {syn.VID_A, syn.VID_B, "DDDDDDDDDDD"}
    assert mf.seen_ids(data) >= {syn.VID_A, syn.VID_B}   # decided videos stay decided
    data["sources"][1]["removed"] = False
    assert mf.removed_video_ids(data) == {syn.VID_A}


def test_removed_video_ids_survives_a_broken_manifest():
    assert mf.removed_video_ids({"sources": "x", "videos": {"A": {"source": [1]}}}) == set()
    assert mf.removed_video_ids({}) == set()


def test_save_load_round_trip_and_name(home):
    root = syn.build_skill(home)
    data = mf.load(root)
    data["version"] = "1.1.0"
    mf.save(root, data)
    assert mf.load(root)["version"] == "1.1.0"
    assert not list(root.glob("*.tmp"))
    assert mf.skill_name(root) == "demo-skill"


def test_load_errors_are_skill_errors(tmp_path):
    with pytest.raises(mf.SkillError):
        mf.load(tmp_path)
    (tmp_path / "manifest.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(mf.SkillError):
        mf.load(tmp_path)
    assert mf.skill_name(tmp_path) == tmp_path.name


def test_resolve_skill_by_name_and_path(home, tmp_path):
    root = syn.build_skill(home)
    assert mf.resolve_skill("demo-skill") == root
    assert mf.resolve_skill(str(root)) == root.resolve()
    with pytest.raises(mf.SkillError):
        mf.resolve_skill("nope")
    with pytest.raises(mf.SkillError):
        mf.resolve_skill("../skills/demo-skill")
