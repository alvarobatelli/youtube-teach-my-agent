import subprocess
import sys

import pytest

from ytma_lib import setup_check


@pytest.fixture
def home(tmp_path, monkeypatch):
    path = tmp_path / "ytma"
    monkeypatch.setenv("YTMA_HOME", str(path))
    return path


def test_setup_check_installs_the_runner(home):
    result = setup_check.run_checks()
    runner = (home / "bin" / "ytma.py").resolve()
    assert result["runner"] == str(runner) and runner.is_file() and "runner_error" not in result
    assert (home / "bin" / "ytma_lib" / "cli.py").is_file()
    assert not list((home / "bin").rglob("__pycache__")) and not list((home / "bin").rglob("*.pyc"))


def test_setup_check_prints_the_local_run_prefix_and_mode(home):
    result = setup_check.run_checks()
    runner = result["runner"]
    assert result["local_run"] == f'uv run --with "onnx-asr[cpu,hub]>=0.13" "{runner}"'
    assert result["local_mode"] == "off"
    home.joinpath("config.json").write_text('{"local": "parakeet"}', encoding="utf-8")
    assert setup_check.run_checks()["local_mode"] == "parakeet"


def test_local_run_falls_back_to_this_script_when_there_is_no_runner(home, monkeypatch):
    monkeypatch.setattr(setup_check, "install_runner", lambda: (None, "denied"))
    result = setup_check.run_checks()
    script = setup_check.SCRIPTS_DIR / "ytma.py"
    assert result["runner"] is None and result["local_run"] == f'uv run --with "onnx-asr[cpu,hub]>=0.13" "{script}"'


def test_the_onnx_hint_points_to_uv_in_every_place(home, monkeypatch):
    monkeypatch.delitem(sys.modules, "onnx_asr", raising=False)
    monkeypatch.setattr(setup_check.transcribe.importlib.util, "find_spec", lambda name: None)
    hint = next(c["hint"] for c in setup_check.run_checks()["checks"] if c["name"] == "onnx-asr")
    assert setup_check.transcribe.ONNX_HINT in hint
    assert 'uv run --with "onnx-asr[cpu,hub]>=0.13"' in hint and "same Python" in hint


def test_the_runner_runs_on_its_own(home):
    runner = setup_check.run_checks()["runner"]
    done = subprocess.run([sys.executable, runner, "--version"], capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0 and done.stdout.startswith("ytma ")


def test_running_again_replaces_the_runner_and_leaves_no_leftovers(home):
    setup_check.run_checks()
    (home / "bin" / "stale.txt").write_text("from an older version", encoding="utf-8")
    (home / "bin" / "ytma_lib" / "cli.py").write_text("broken", encoding="utf-8")
    setup_check.run_checks()
    assert not (home / "bin" / "stale.txt").exists()
    assert (home / "bin" / "ytma_lib" / "cli.py").read_text(encoding="utf-8") != "broken"
    assert sorted(p.name for p in home.iterdir() if p.name.startswith("bin")) == ["bin"]


def test_running_from_the_runner_does_not_copy_onto_itself(home, monkeypatch):
    runner = setup_check.run_checks()["runner"]
    marker = home / "bin" / "marker.txt"
    marker.write_text("kept", encoding="utf-8")
    monkeypatch.setattr(setup_check, "SCRIPTS_DIR", home / "bin")
    assert setup_check.run_checks()["runner"] == runner and marker.exists()


def test_a_failed_copy_is_reported_and_keeps_the_old_runner(home, monkeypatch):
    setup_check.run_checks()

    def fail(src, dst, **kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr(setup_check.shutil, "copytree", fail)
    monkeypatch.setattr(setup_check, "_ytdlp_version", lambda: "2027.1.1")  # do not depend on yt-dlp being installed here
    result = setup_check.run_checks()
    assert result["runner"] is None and "denied" in result["runner_error"] and result["ok"] is True
    assert (home / "bin" / "ytma.py").is_file()
    assert not [p for p in home.iterdir() if ".tmp-" in p.name]
