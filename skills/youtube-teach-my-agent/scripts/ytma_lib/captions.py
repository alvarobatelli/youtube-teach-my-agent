"""Captions (json3, vtt, srt, or already-formatted text) -> transcript blocks.

A segment is (start_seconds, text). A block is (start_seconds_int, text) and
becomes one transcript line: ``[m:ss] text`` (``[h:mm:ss]`` from one hour on).
"""
import html
import json
import re

BLOCK_SECONDS = 30
TS_PATTERN = r"(?:\d+:)?\d{1,2}:\d{2}"
TS_RE = re.compile(rf"^{TS_PATTERN}$")
LINE_RE = re.compile(rf"^\[({TS_PATTERN})\]\s?(.*)$")
CUE_TIME_RE = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})")
TAG_RE = re.compile(r"<[^>]*>")
SPACE_RE = re.compile(r"\s+")


def fmt_ts(seconds):
    s = int(max(0, seconds))
    hours, rest = divmod(s, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02d}:{secs:02d}" if hours else f"{minutes}:{secs:02d}"


def parse_ts(text):
    """'m:ss' or 'h:mm:ss' -> seconds. Raises ValueError."""
    text = text.strip()
    if not TS_RE.match(text):
        raise ValueError(f"not a timestamp (m:ss or h:mm:ss): {text!r}")
    parts = [int(p) for p in text.split(":")]
    seconds = 0
    for part in parts:
        seconds = seconds * 60 + part
    return seconds


def _clean(text):
    return SPACE_RE.sub(" ", html.unescape(TAG_RE.sub("", text))).strip()


def parse_json3(text):
    """YouTube json3 -> segments. Events without segs or with only newlines are skipped."""
    data = json.loads(text.lstrip("﻿"))
    out = []
    for event in data.get("events", []) if isinstance(data, dict) else []:
        segs = event.get("segs")
        if not segs:
            continue
        line = _clean("".join(seg.get("utf8", "") for seg in segs).replace("\n", " "))
        if line:
            out.append((event.get("tStartMs", 0) / 1000.0, line))
    return out


def _cue_seconds(stamp):
    match = CUE_TIME_RE.search(stamp)
    if not match:
        return None
    hours, minutes, seconds, frac = match.groups()
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds) + int(frac.ljust(3, "0")) / 1000.0


def parse_cues(text):
    """WebVTT or SRT -> segments. Rolling auto-caption lines are emitted once."""
    text = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    out = []
    previous = []
    for block in re.split(r"\n{2,}", text):
        lines = block.split("\n")
        at = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if at is None:
            continue
        start = _cue_seconds(lines[at].split("-->")[0])
        if start is None:
            continue
        body = [c for c in (_clean(line) for line in lines[at + 1:]) if c]
        fresh = [line for line in body if line not in previous]
        previous = body or previous
        if fresh:
            out.append((start, " ".join(fresh)))
    return out


def _grows(last, line):
    """True when `line` is `last` with more words after it (never a longer word: "the" vs "theory")."""
    return line.startswith(last) and not line[len(last):][:1].isalnum()


def dedupe(segments):
    """Drop repeated text and collapse growing prefixes (rolling windows)."""
    out = []
    for start, line in segments:
        if out:
            last = out[-1][1]
            if line == last:
                continue
            if _grows(last, line):
                out[-1] = (out[-1][0], line)
                continue
        out.append((start, line))
    return out


def build_blocks(segments, block_s=BLOCK_SECONDS):
    """Group segments into ~30 s blocks: list of (start_int, text)."""
    groups = []
    for start, line in dedupe(segments):
        if not groups or start - groups[-1][0] >= block_s:
            groups.append([start, [line]])
        else:
            groups[-1][1].append(line)
    return [(int(start), SPACE_RE.sub(" ", " ".join(lines)).strip()) for start, lines in groups]


def format_transcript(blocks):
    return "".join(f"[{fmt_ts(start)}] {text}\n" for start, text in blocks)


def parse_transcript(text):
    """transcript.txt -> blocks. Unmarked lines continue the previous block."""
    blocks = []
    for raw in text.lstrip("﻿").splitlines():
        line = raw.strip()
        if not line:
            continue
        match = LINE_RE.match(line)
        if match:
            blocks.append([parse_ts(match.group(1)), match.group(2).strip()])
        elif blocks:
            blocks[-1][1] = (blocks[-1][1] + " " + line).strip()
    return [(start, line) for start, line in blocks]


def detect_format(text):
    head = text.lstrip("﻿").lstrip()
    if head.startswith("{"):
        return "json3"
    if head.startswith("WEBVTT"):
        return "vtt"
    if "-->" in head[:2000]:
        return "srt"
    if LINE_RE.match(head.split("\n", 1)[0].strip()):
        return "txt"
    raise ValueError("unknown transcript format: expected json3, vtt, srt, or lines like '[0:00] text'")


def blocks_from_text(text, fmt=None):
    """Any supported caption text -> blocks. Raises ValueError when nothing usable."""
    fmt = fmt or detect_format(text)
    if fmt == "json3":
        blocks = build_blocks(parse_json3(text))
    elif fmt in ("vtt", "srt"):
        blocks = build_blocks(parse_cues(text))
    elif fmt == "txt":
        blocks = parse_transcript(text)
    else:
        raise ValueError(f"unsupported caption format: {fmt}")
    if not blocks:
        raise ValueError("no caption text found")
    return blocks


def count_words(blocks):
    return sum(len(text.split()) for _, text in blocks)
