# /// script
# requires-python = ">=3.11"
# dependencies = ["yt-dlp>=2026.12.12"]
# ///
"""ytma: turn YouTube videos into agent skills and keep them updated.

Run with:  uv run scripts/ytma.py <command>
Fallback:  python -m pip install -U "yt-dlp>=2026.12.12" && python scripts/ytma.py <command>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from ytma_lib.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
