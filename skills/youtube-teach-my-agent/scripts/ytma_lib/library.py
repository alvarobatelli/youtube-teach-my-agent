"""The video library: library/<video_id>/{meta.json, transcript.txt, note.md}."""
import json
import os
import re
import tempfile
from pathlib import Path

from . import config

ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def video_dir(video_id):
    """Folder of one video. Raises ValueError for anything but an 11-char id."""
    if not isinstance(video_id, str) or not ID_RE.match(video_id):
        raise ValueError(f"not a YouTube video id: {video_id!r}")
    return config.library_dir() / video_id


def _atomic_write(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-", suffix=path.suffix)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def has_video(video_id):
    """True when both meta.json and transcript.txt exist."""
    try:
        folder = video_dir(video_id)
    except ValueError:
        return False
    return (folder / "meta.json").is_file() and (folder / "transcript.txt").is_file()


def read_meta(video_id):
    """meta.json as a dict, or None when missing or unreadable."""
    try:
        data = json.loads((video_dir(video_id) / "meta.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def write_meta(video_id, meta):
    _atomic_write(video_dir(video_id) / "meta.json", json.dumps(meta, ensure_ascii=False, indent=2) + "\n")


def read_transcript(video_id):
    """transcript.txt as text, or None when missing."""
    try:
        return (video_dir(video_id) / "transcript.txt").read_text(encoding="utf-8-sig")
    except OSError:
        return None


def write_transcript(video_id, text):
    _atomic_write(video_dir(video_id) / "transcript.txt", text)


def read_note(video_id):
    try:
        return (video_dir(video_id) / "note.md").read_text(encoding="utf-8-sig")
    except OSError:
        return None


def write_note(video_id, text):
    _atomic_write(video_dir(video_id) / "note.md", text)


def write_video(video_id, meta, transcript):
    """Store transcript first, then meta, so a half-written entry is never 'in the library'."""
    write_transcript(video_id, transcript)
    write_meta(video_id, meta)


def list_ids():
    """Ids of every video that has meta.json and transcript.txt, sorted."""
    root = config.library_dir()
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if ID_RE.match(p.name) and has_video(p.name))
