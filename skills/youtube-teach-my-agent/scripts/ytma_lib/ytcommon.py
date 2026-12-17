"""Constants and errors shared by the YouTube modules (youtube.py re-exports them)."""
import re

ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
BLOCKED_MARKS = ("not a bot", "http error 429", "too many requests", "sign in to confirm", "http error 403", "forbidden", "rate-limit", "rate limit", "login required")
# Network, local or format problems: worth a retry, never "the video is gone".
TRANSIENT_MARKS = ("http error 5", "service unavailable", "temporarily unavailable", "timed out", "timeout", "temporary failure",
                   "name resolution", "getaddrinfo", "connection", "network is unreachable", "ssl:", "certificate",
                   "requested format is not available", "decrypt", "cookie", "database is locked")
UNAVAILABLE_MARKS = ("unavailable", "private video", "has been removed", "removed by", "deleted", "terminated", "members-only", "members only", "join this channel", "copyright", "no longer available", "does not exist", "not made this video available")


class YtError(Exception):
    """kind: 'blocked' | 'unavailable' | 'error'."""

    def __init__(self, kind, message):
        super().__init__(message)
        self.kind = kind
        self.message = message


def classify_error(message):
    """'blocked' (retry with cookies), 'unavailable' (private, removed, members-only, region or age), else 'error'."""
    text = str(message).lower()
    if any(mark in text for mark in BLOCKED_MARKS):
        return "blocked"
    if any(mark in text for mark in TRANSIENT_MARKS):
        return "error"
    if any(mark in text for mark in UNAVAILABLE_MARKS):
        return "unavailable"
    return "error"


def wrap_error(exc):
    message = ANSI_RE.sub("", str(exc)).strip()
    return YtError(classify_error(message), message)
