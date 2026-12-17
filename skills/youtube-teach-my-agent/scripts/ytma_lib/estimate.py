"""Hours and token estimates (rough, for the approval list).

The one formula: est_tokens = duration_s * 3.3 (reading) + 1,500 (writing the note).
Every est_tokens in the output, per video and in totals, already includes the note.
"""

TOKENS_PER_SECOND = 3.3   # reading a transcript: about 200 tokens per minute
NOTE_TOKENS = 1500        # writing one note per video
TOKENS_PER_WORD = 1.4     # fallback when only the word count is known


def read_tokens(duration_s=None, words=None):
    if duration_s:
        return round(duration_s * TOKENS_PER_SECOND)
    if words:
        return round(words * TOKENS_PER_WORD)
    return 0


def est_tokens(duration_s=None, words=None):
    """Reading the transcript plus writing the note (do not add NOTE_TOKENS again)."""
    return read_tokens(duration_s, words) + NOTE_TOKENS


def totals(videos):
    """{count, hours, est_tokens} for a list of video dicts (duration_s may be null)."""
    seconds = sum(v.get("duration_s") or 0 for v in videos)
    return {
        "count": len(videos),
        "hours": round(seconds / 3600, 1),
        "est_tokens": sum(est_tokens(v.get("duration_s")) for v in videos),
    }
