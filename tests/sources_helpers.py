"""Shared helpers for the sources tests (synthetic data only, no network)."""
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures" / "sources"


def fixture_text(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def entries(*exts):
    return [{"ext": ext, "url": f"https://example.invalid/cap.{ext}"} for ext in exts]


def video(vid="aaaaaaaaaaa", title="A title", seconds=600, date="2026-12-01", channel="Some Channel"):
    return {"id": vid, "url": f"https://www.youtube.com/watch?v={vid}", "title": title, "channel": channel,
            "channel_id": None, "upload_date": date, "duration_s": seconds}
