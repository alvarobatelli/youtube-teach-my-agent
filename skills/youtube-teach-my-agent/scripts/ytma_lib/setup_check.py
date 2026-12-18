"""setup-check: what is installed, what is missing, and how to fix it.

It also refreshes the stable runner, a copy of the running scripts in <data folder>/bin,
so a schedule keeps working when the skill folder moves or is updated.
"""
import os
import re
import shutil
import sys
from importlib import metadata
from pathlib import Path

from . import config, transcribe, youtube

SCRIPTS_DIR = Path(__file__).resolve().parent.parent  # holds ytma.py and ytma_lib/
INSTALL_YTDLP = 'python -m pip install -U "yt-dlp>=2026.12.12"  (or run through: uv run scripts/ytma.py ...)'


def parse_version(text):
    """'2026.12.12' or '2026.12.12.232748' -> (2026, 12, 12, ...); None when unreadable."""
    nums = re.findall(r"\d+", str(text or ""))
    return tuple(int(n) for n in nums[:4]) if len(nums) >= 3 else None


def version_ok(found, minimum=youtube.MIN_YTDLP):
    have, need = parse_version(found), parse_version(minimum)
    return have is not None and have[:3] >= need[:3]


def _check(name, ok, required, version=None, hint=None):
    return {"name": name, "ok": bool(ok), "required": required, "version": version, "hint": None if ok else hint}


def _ytdlp_version():
    try:
        return metadata.version("yt-dlp")
    except metadata.PackageNotFoundError:
        return None


def install_runner():
    """Copy ytma.py and ytma_lib/ (no caches) to <data folder>/bin and swap it in with renames.

    Returns (absolute path of bin/ytma.py, None), or (None, reason) when it cannot be done.
    """
    dest = config.home().resolve() / "bin"
    target = dest / "ytma.py"
    if SCRIPTS_DIR.resolve() == dest:  # already running from the runner
        return str(target), None
    tmp, old = dest.with_name(f"bin.tmp-{os.getpid()}"), dest.with_name(f"bin.old-{os.getpid()}")
    try:
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir(parents=True)
        shutil.copy2(SCRIPTS_DIR / "ytma.py", tmp / "ytma.py")
        shutil.copytree(SCRIPTS_DIR / "ytma_lib", tmp / "ytma_lib", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        if dest.exists():
            os.replace(dest, old)
        try:
            os.replace(tmp, dest)
        except OSError:
            if old.exists() and not dest.exists():
                os.replace(old, dest)  # put the previous runner back
            raise
    except OSError as exc:
        shutil.rmtree(tmp, ignore_errors=True)
        return None, f"could not update the runner in {dest}: {exc}"
    shutil.rmtree(old, ignore_errors=True)
    return str(target), None


def run_checks():
    py = sys.version_info
    ytdlp = _ytdlp_version()
    data = config.home()
    checks = [
        _check("python", py >= (3, 11), True, f"{py.major}.{py.minor}.{py.micro}", "Python 3.11 or newer is required"),
        _check("yt-dlp", version_ok(ytdlp), True, ytdlp,
               f"yt-dlp {youtube.MIN_YTDLP} or newer is required (older versions break on current YouTube): {INSTALL_YTDLP}"),
        _check("data-folder", config.is_writable(data), True, str(data),
               "The data folder is not writable; set YTMA_HOME to a folder you can write to"),
        _check("ffmpeg", shutil.which("ffmpeg"), False, shutil.which("ffmpeg"),
               "Optional, only for --local transcription of videos without captions: install ffmpeg and put it on PATH"),
        _check("onnx-asr", transcribe.has_onnx_asr(), False, None,
               f"Optional, only for --local transcription. {transcribe.ONNX_HINT}"),
    ]
    runner, runner_error = install_runner() if checks[2]["ok"] else (None, "the data folder is not writable")
    out = {"ok": all(c["ok"] for c in checks if c["required"]),
           "checks": checks,
           "local_transcription": all(c["ok"] for c in checks if c["name"] in ("ffmpeg", "onnx-asr")),
           "local_mode": config.load_config()["local"],
           "local_run": transcribe.local_run_prefix(runner or SCRIPTS_DIR / "ytma.py"),
           "runner": runner}
    if runner_error:
        out["runner_error"] = runner_error
    return out


def cmd_setup_check(args):
    return run_checks()


def register(subparsers):
    parser = subparsers.add_parser("setup-check", help="check Python, yt-dlp, the data folder and the optional local-transcription tools")
    parser.set_defaults(func=cmd_setup_check)
