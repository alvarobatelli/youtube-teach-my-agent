"""Synthetic library and skill used by the skill, verify, history and install tests.

Everything here is invented text about baking. No network, no real videos.
"""
from __future__ import annotations

import json
from pathlib import Path

VID_A = "AAAAAAAAAAA"   # 10 minutes, recent
VID_B = "BBBBBBBBBBB"   # 70 minutes, old
VID_C = "CCCCCCCCCCC"   # in the library, not used by the skill

TRANSCRIPTS = {
    VID_A: [
        "[0:00] welcome back today we talk about sourdough starters",
        "[0:30] feed your starter twice a day with equal parts flour and water",
        "[1:00] the temperature of the kitchen changes how fast it rises",
        "[1:30] a warm kitchen means more frequent feedings",
        "[2:00] if you see a dark liquid on top just stir it back in",
        "[2:30] do not use chlorinated tap water without letting it rest",
        "[9:30] thanks for watching see you next week",
    ],
    VID_B: [
        "[0:00] long form class on baking bread at home",
        "[1:05:00] proof the dough until it has grown by about half",
        "[1:05:30] a floured finger poke should leave a slow dent",
    ],
    VID_C: ["[0:00] unrelated video about cooking rice"],
}

METAS = {
    VID_A: {"title": "Sourdough starters", "channel": "Baker A", "upload_date": "2026-06-01",
            "duration_s": 600, "language": "en"},
    VID_B: {"title": "Home bread class", "channel": "Baker B", "upload_date": "2024-01-10",
            "duration_s": 4200, "language": "en"},
    VID_C: {"title": "Rice basics", "channel": "Cook C", "upload_date": "2026-05-20",
            "duration_s": 300, "language": "en"},
}

SKILL_MD = """---
name: demo-skill
description: Use when the user asks about sourdough and home bread baking.
---

# Demo skill

Read the topic files before answering.
"""

TOPIC = """# Starters

### Feed twice a day
- When: the starter is active
- Do: feed it twice a day with equal parts flour and water
- Why: it keeps the yeast fed
- Strength: 1 video, 1 creator
- Sources: [yt:AAAAAAAAAAA@0:30] "feed your starter twice a day with equal parts flour and water"
- Date: 2026-06-01

### Proof by poke
- Do: poke the dough with a floured finger
- Sources: [yt:BBBBBBBBBBB@1:05:30] "a floured finger poke should leave a slow dent"
"""

SOURCES_MD = """# Sources

- Baker A, [Sourdough starters](https://www.youtube.com/watch?v=AAAAAAAAAAA)
- Baker B, [Home bread class](https://youtu.be/BBBBBBBBBBB)

Made with [youtube-teach-my-agent](https://github.com/alvarobatelli/youtube-teach-my-agent)
"""


def manifest_data(**over) -> dict:
    data = {
        "schema": 1, "name": "demo-skill", "version": "1.0.0", "language": "en",
        "scope": {"include": ["bread"], "exclude": ["gluten free"]},
        "sources": [
            {"type": "video", "id": VID_A},
            {"type": "channel", "url": "https://www.youtube.com/@bakerb",
             "channel_id": "UC" + "b" * 22, "filters": {"match": [], "since": None,
                                                        "min_minutes": None, "max_minutes": None}},
        ],
        "videos": {VID_A: {"status": "used", "source": 0, "added": "2026-06-02"},
                   VID_B: {"status": "used", "source": 1, "added": "2026-06-02"}},
        "made_with": "youtube-teach-my-agent 0.1.0",
    }
    data.update(over)
    return data


def build_library(home: Path) -> Path:
    lib = home / "library"
    for vid, lines in TRANSCRIPTS.items():
        d = lib / vid
        d.mkdir(parents=True, exist_ok=True)
        meta = {"id": vid, "url": f"https://www.youtube.com/watch?v={vid}", **METAS[vid]}
        (d / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        (d / "transcript.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return lib


def build_skill(home: Path, name: str = "demo-skill") -> Path:
    """A valid skill under ``home/skills/<name>`` plus the library it cites."""
    build_library(home)
    root = home / "skills" / name
    (root / "topics").mkdir(parents=True, exist_ok=True)
    (root / "SKILL.md").write_text(SKILL_MD, encoding="utf-8")
    (root / "topics" / "starters.md").write_text(TOPIC, encoding="utf-8")
    (root / "sources.md").write_text(SOURCES_MD, encoding="utf-8")
    for fname in ("disagreements.md", "gaps.md", "house-rules.md"):
        (root / fname).write_text(f"# {fname[:-3]}\n", encoding="utf-8")
    (root / "CHANGELOG.md").write_text("# Changelog\n\n## 1.0.0\n- first version\n", encoding="utf-8")
    data = manifest_data(name=name)
    (root / "manifest.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    return root
