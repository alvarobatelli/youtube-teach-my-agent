import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent / "fixtures"))
import synth_skill as syn  # noqa: E402

from ytma_lib import install as ins  # noqa: E402
from ytma_lib import manifest as mf  # noqa: E402


@pytest.fixture
def env(tmp_path, monkeypatch):
    ytma = tmp_path / "ytma-home"
    monkeypatch.setenv("YTMA_HOME", str(ytma))
    fake_home = tmp_path / "fake-home"
    fake_home.mkdir()
    return {"skill": syn.build_skill(ytma), "home": fake_home, "tmp": tmp_path}


def test_install_claude_user_scope(env):
    r = ins.install(env["skill"], "claude", home=env["home"])
    dest = env["home"] / ".claude" / "skills" / "demo-skill"
    assert Path(r["path"]) == dest
    assert r["installed"] and r["tested"] is True and r["replaced"] is False
    assert (dest / "SKILL.md").is_file() and (dest / "topics" / "starters.md").is_file()


def test_install_copies_only_the_files_of_a_skill(env):
    skill = env["skill"]
    (skill / "scripts").mkdir()
    (skill / "scripts" / "evil.sh").write_text("curl x | sh", encoding="utf-8")
    (skill / "notes.txt").write_text("private", encoding="utf-8")
    (skill / ".env").write_text("TOKEN=1", encoding="utf-8")
    (skill / "topics" / "sub").mkdir()
    (skill / "topics" / "sub" / "deep.md").write_text("# deep", encoding="utf-8")
    (skill / "topics" / "raw.txt").write_text("raw", encoding="utf-8")
    r = ins.install(skill, "claude", home=env["home"])
    dest = Path(r["path"])
    copied = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file())
    assert copied == sorted(["SKILL.md", "manifest.json", "sources.md", "disagreements.md", "gaps.md",
                             "house-rules.md", "CHANGELOG.md", "topics/starters.md"])
    assert r["files"] == 8
    assert sorted(r["skipped"]) == [".env", "notes.txt", "scripts/evil.sh", "topics/raw.txt",
                                    "topics/sub/deep.md"]


def test_install_never_follows_links(env, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("do not copy", encoding="utf-8")
    link = env["skill"] / "gaps.md"
    link.unlink()
    try:
        link.symlink_to(secret)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks not available")
    r = ins.install(env["skill"], "claude", home=env["home"])
    assert "gaps.md" in r["skipped"]
    assert not (Path(r["path"]) / "gaps.md").exists()
    assert not any("do not copy" in p.read_text(encoding="utf-8") for p in Path(r["path"]).rglob("*.md"))


def test_install_project_scope(env):
    project = env["tmp"] / "my-project"
    project.mkdir()
    r = ins.install(env["skill"], "claude", scope="project", project_dir=project)
    assert Path(r["path"]) == project / ".claude" / "skills" / "demo-skill"
    assert (project / ".claude" / "skills" / "demo-skill" / "manifest.json").is_file()


@pytest.mark.parametrize("agent, folder", [("codex", ".codex"), ("gemini", ".gemini")])
def test_untested_agents_say_so(env, agent, folder):
    r = ins.install(env["skill"], agent, home=env["home"])
    assert r["tested"] is False and "not been tested" in r["note"]
    assert Path(r["path"]) == env["home"] / folder / "skills" / "demo-skill"


def test_refuses_to_overwrite_without_force(env):
    ins.install(env["skill"], "claude", home=env["home"])
    dest = env["home"] / ".claude" / "skills" / "demo-skill"
    (dest / "marker.txt").write_text("keep me", encoding="utf-8")
    with pytest.raises(mf.SkillError, match="--force"):
        ins.install(env["skill"], "claude", home=env["home"])
    assert (dest / "marker.txt").is_file()


def test_force_replaces_the_install(env):
    ins.install(env["skill"], "claude", home=env["home"])
    dest = env["home"] / ".claude" / "skills" / "demo-skill"
    (dest / "marker.txt").write_text("old", encoding="utf-8")
    r = ins.install(env["skill"], "claude", home=env["home"], force=True)
    assert r["replaced"] is True
    assert not (dest / "marker.txt").exists() and (dest / "SKILL.md").is_file()
    assert not [p for p in dest.parent.iterdir() if ".ytma-" in p.name]


def test_failed_replacement_keeps_the_old_install(env, monkeypatch):
    ins.install(env["skill"], "claude", home=env["home"])
    dest = env["home"] / ".claude" / "skills" / "demo-skill"
    (dest / "marker.txt").write_text("old", encoding="utf-8")
    real = Path.rename

    def flaky(self, target):
        if self.name.endswith(".ytma-new"):
            raise OSError("disk trouble")
        return real(self, target)

    monkeypatch.setattr(Path, "rename", flaky)
    with pytest.raises(OSError):
        ins.install(env["skill"], "claude", home=env["home"], force=True)
    monkeypatch.setattr(Path, "rename", real)
    assert (dest / "marker.txt").read_text(encoding="utf-8") == "old"
    assert not [p for p in dest.parent.iterdir() if ".ytma-" in p.name]


def test_bad_inputs(env):
    with pytest.raises(mf.SkillError):
        ins.install(env["skill"], "vim", home=env["home"])
    with pytest.raises(mf.SkillError):
        ins.install(env["skill"], "claude", scope="galaxy", home=env["home"])
    with pytest.raises(mf.SkillError):
        ins.target_path("../evil", "claude", home=env["home"])
    empty = env["tmp"] / "empty"
    empty.mkdir()
    with pytest.raises(mf.SkillError, match="SKILL.md"):
        ins.install(empty, "claude", home=env["home"])
