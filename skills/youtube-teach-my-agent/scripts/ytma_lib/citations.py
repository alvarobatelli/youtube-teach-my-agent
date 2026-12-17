"""Citation tags, rule sections and transcript matching.

Tag: ``[yt:<11-char id>@<m:ss|h:mm:ss>]`` optionally followed by ``"short quote"``.
A rule is a ``### heading`` section of a topic file.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher

# The quote may sit in ASCII or typographic marks: "..." “...” „...“ «...» 「...」
TAG_RE = re.compile(
    r'\[yt:([A-Za-z0-9_-]{11})@((?:\d+:)?\d{1,2}:\d{2})\]'
    r'(?:\s*(?:"([^"\n]+)"|“([^”\n]+)”|„([^“”\n]+)[“”]|«\s?([^»\n]+?)\s?»|「([^」\n]+)」))?'
)
TRANSCRIPT_LINE_RE = re.compile(r"^\[((?:\d+:)?\d{1,2}:\d{2})\]\s?(.*)$")
RULE_RE = re.compile(r"^###\s+(.*\S)\s*$")
HEADING_RE = re.compile(r"^#{1,3}\s")
FENCE_RE = re.compile(r"^\s*(```|~~~)")

MAX_QUOTE_WORDS = 25
MATCH_THRESHOLD = 0.8
MATCH_RADIUS_S = 90
EXCERPT_RADIUS_S = 30


@dataclass(frozen=True)
class Citation:
    video_id: str
    seconds: int  # -1 when the stamp is not a valid time
    stamp: str
    quote: str | None
    line: int


@dataclass
class Rule:
    title: str
    line: int
    citations: list[Citation] = field(default_factory=list)


def parse_time(stamp: str) -> int:
    """'m:ss' or 'h:mm:ss' to seconds. Raises ValueError on a bad stamp."""
    parts = [int(p) for p in stamp.split(":")]
    if len(parts) == 2:
        m, s = parts
        h = 0
    elif len(parts) == 3:
        h, m, s = parts
        if m >= 60:
            raise ValueError(f"bad minutes in {stamp!r}")
    else:
        raise ValueError(f"bad time {stamp!r}")
    if s >= 60:
        raise ValueError(f"bad seconds in {stamp!r}")
    return h * 3600 + m * 60 + s


def format_time(seconds: int | float) -> str:
    seconds = max(0, int(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def link(video_id: str, seconds: int) -> str:
    return f"https://youtu.be/{video_id}?t={int(seconds)}"


def word_count(text: str) -> int:
    return len(text.split())


def find_citations(text: str, first_line: int = 1) -> list[Citation]:
    """All tags in ``text``, with the line number of each (tags never span lines)."""
    found: list[Citation] = []
    for offset, line in enumerate(text.splitlines()):
        for m in TAG_RE.finditer(line):
            try:
                secs = parse_time(m.group(2))
            except ValueError:
                secs = -1
            quote = next((g for g in m.groups()[2:] if g is not None), None)
            found.append(Citation(m.group(1), secs, m.group(2), quote, first_line + offset))
    return found


def split_rules(text: str) -> list[Rule]:
    """Split a topic file into rules (``###`` sections) with their citations."""
    rules: list[Rule] = []
    current: Rule | None = None
    in_fence = False
    for n, line in enumerate(text.splitlines(), start=1):
        if FENCE_RE.match(line):
            in_fence = not in_fence
        if not in_fence:
            m = RULE_RE.match(line)
            if m:
                current = Rule(m.group(1), n)
                rules.append(current)
                continue
            if HEADING_RE.match(line):
                current = None
                continue
        if current is not None:
            current.citations.extend(find_citations(line, first_line=n))
    return rules


def normalize(text: str) -> str:
    """Lowercase, strip accents and punctuation, collapse spaces."""
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[\W_]+", " ", text)
    return " ".join(text.split())


def parse_transcript(text: str) -> list[tuple[int, str]]:
    """``transcript.txt`` to ``[(start_seconds, text)]``. Bad lines are skipped."""
    blocks: list[tuple[int, str]] = []
    for line in text.splitlines():
        m = TRANSCRIPT_LINE_RE.match(line.strip())
        if not m:
            continue
        try:
            blocks.append((parse_time(m.group(1)), m.group(2).strip()))
        except ValueError:
            continue
    return blocks


def _window(blocks: list[tuple[int, str]], at: int, radius: int) -> list[str]:
    """Normalized words of the blocks starting within ``radius`` seconds of ``at``."""
    words: list[str] = []
    for start, text in blocks:
        if abs(start - at) <= radius:
            words.extend(normalize(text).split())
    return words


def _fuzzy(q_words: list[str], words: list[str]) -> float:
    """Best similarity of the quote against windows of the transcript (the quote's
    length plus or minus 3 words). A quote without spaces (Chinese, Japanese) is
    compared character by character instead."""
    q = " ".join(q_words)
    matcher = SequenceMatcher(None, autojunk=False)
    matcher.set_seq2(q)
    best = 0.0
    if len(q_words) == 1 and len(q) > 6:  # no word boundaries: slide over characters
        hay, n = "".join(words), len(q)
        step = max(1, n // 8)
        for size in sorted({max(1, n - 2), n, n + 2}):
            for i in range(0, max(1, len(hay) - size + 1), step):
                matcher.set_seq1(hay[i:i + size])
                if matcher.real_quick_ratio() > best and matcher.quick_ratio() > best:
                    best = max(best, matcher.ratio())
        return best
    n = len(q_words)
    for size in sorted({min(max(1, s), len(words)) for s in range(n - 3, n + 4)}):
        for i in range(len(words) - size + 1):
            matcher.set_seq1(" ".join(words[i:i + size]))
            if matcher.real_quick_ratio() <= best or matcher.quick_ratio() <= best:
                continue
            best = max(best, matcher.ratio())
    return best


def quote_check(quote: str, blocks: list[tuple[int, str]], at: int,
                radius: int = MATCH_RADIUS_S) -> tuple[str, float]:
    """Compare ``quote`` with the transcript blocks starting within ``radius`` seconds
    of ``at``.

    ``("exact", 1.0)``: the normalized quote is contained in the normalized text (also
    with all spaces removed, for languages written without them).
    ``("approximate", score)``: similarity of ``MATCH_THRESHOLD`` or more, but not
    contained; the agent must look at it (one changed word can flip the meaning).
    ``("missing", score)``: below the threshold.
    """
    q_words = normalize(quote).split()
    words = _window(blocks, at, radius)
    if not q_words or not words:
        return "missing", 0.0
    hay = " " + " ".join(words) + " "
    if " " + " ".join(q_words) + " " in hay or "".join(q_words) in "".join(words):
        return "exact", 1.0
    score = _fuzzy(q_words, words)
    return ("approximate" if score >= MATCH_THRESHOLD else "missing"), score


def quote_score(quote: str, blocks: list[tuple[int, str]], at: int,
                radius: int = MATCH_RADIUS_S) -> float:
    """Similarity (0..1) of ``quote`` to the transcript near ``at``; 1.0 means contained."""
    return quote_check(quote, blocks, at, radius)[1]


def excerpt(blocks: list[tuple[int, str]], at: int, radius: int = EXCERPT_RADIUS_S) -> str:
    """Transcript lines starting within ``radius`` seconds of ``at``."""
    lines = [f"[{format_time(t)}] {txt}" for t, txt in blocks if abs(t - at) <= radius]
    return "\n".join(lines)
