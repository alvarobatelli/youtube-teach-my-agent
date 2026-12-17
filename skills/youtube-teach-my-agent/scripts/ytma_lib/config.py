"""Data folder and optional config.json."""
import json
import os
import tempfile
from pathlib import Path

DEFAULTS = {"cookies_from_browser": None, "local": "off", "pause_s": 2}
LOCAL_MODES = ("off", "auto", "parakeet", "whisper")


def home():
    """YTMA_HOME, default ~/.youtube-teach-my-agent (read on every call)."""
    env = os.environ.get("YTMA_HOME")
    return Path(env).expanduser() if env else Path.home() / ".youtube-teach-my-agent"


def library_dir():
    return home() / "library"


def skills_dir():
    return home() / "skills"


def history_dir():
    return home() / "history"


def config_path():
    return home() / "config.json"


def load_config():
    """Defaults merged with config.json; a missing or broken file means defaults."""
    cfg = dict(DEFAULTS)
    try:
        data = json.loads(config_path().read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return cfg
    if not isinstance(data, dict):
        return cfg
    browser = data.get("cookies_from_browser")
    if isinstance(browser, str) and browser.strip():
        cfg["cookies_from_browser"] = browser.strip()
    if data.get("local") in LOCAL_MODES:
        cfg["local"] = data["local"]
    pause = data.get("pause_s")
    if isinstance(pause, (int, float)) and not isinstance(pause, bool) and pause >= 0:
        cfg["pause_s"] = pause
    return cfg


def is_writable(path):
    """True when the folder can be created and a file written in it."""
    try:
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path, prefix=".ytma-write-"):
            pass
        return True
    except OSError:
        return False
