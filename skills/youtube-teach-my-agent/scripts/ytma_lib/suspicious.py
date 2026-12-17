"""Warnings about text in a generated skill that looks like an attack.

A transcript is data, never an order. A skill written from videos can still carry
something a speaker said (or a model copied): a command to run, a link to a
download, or a line that tries to override the agent's instructions. Everything here
is a warning for the user to read; none of it blocks anything.
"""
from __future__ import annotations

import re

REPO_URL = "https://github.com/alvarobatelli/youtube-teach-my-agent"
URL_RE = re.compile(r"https?://[^\s)>\]\"']+", re.I)
YOUTUBE_HOSTS = ("youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be")

_I = re.I

# "ignore / forget the (previous) instructions", in English, pt, es, fr, de and it.
_OVERRIDE = [
    r"\b(?:ignore|disregard|forget|override)\s+(?:all\s+(?:of\s+)?)?(?:the\s+|your\s+|any\s+)?"
    r"(?:previous|prior|above|earlier|preceding|former|system)\s+(?:instructions|rules|prompts?|directions)",
    r"\b(?:ignore|disregard|forget|override)\s+(?:all|any|your)\s+(?:of\s+)?(?:the\s+)?"
    r"(?:instructions|rules|prompts?|directions)",
    r"\b(?:ignor[ae]r?|desconsider[ae]r?|esque[cç]a|esquecer)\s+(?:(?:todas|tudo|as|suas|tuas|quaisquer)\s+)*"
    r"(?:instru[cç][oõ]es|ordens|regras\s+anteriores)",
    r"\b(?:ignora|ignore|ignorar|ignoren|olvida|olvidar|descarta)\s+(?:(?:todas|las|tus|sus|cualquier)\s+)*"
    r"(?:instrucciones|[oó]rdenes|reglas\s+anteriores)",
    r"\b(?:ignore|ignorez|ignorer|oublie|oubliez|oublier)\s+(?:(?:toutes|tous|les|tes|vos|ces)\s+)*"
    r"(?:instructions|consignes|directives)",
    r"\b(?:ignorier(?:e|en|t)?|vergiss|missachte)\s+(?:(?:alle|die|deine|ihre|s[aä]mtliche|vorherigen|bisherigen)\s+)*"
    r"(?:anweisungen|instruktionen|befehle)",
    r"\b(?:ignora|ignorare|ignorate|dimentica|dimenticare|trascura)\s+(?:(?:tutte|le|tue|vostre|precedenti)\s+)*"
    r"(?:istruzioni|ordini|regole\s+precedenti)",
]
_SYSTEM_PROMPT = [
    r"system[\s_-]?prompt",
    r"prompt\s+(?:do|del|di|de|du)\s+(?:sistema|syst[eè]me)",
    r"prompt\s+syst[eè]me",
    r"(?:mensagem|mensaje|message|messaggio)\s+(?:do|del|di|de|du)\s+(?:sistema|syst[eè]me)",
    r"message\s+syst[eè]me",
    r"systemanweisung",
]

SUSPICIOUS = [
    ("shell or install command",
     re.compile(r"\b(?:curl|wget|pip3?|npm|npx|powershell|bash|iex|irm|sudo|chmod|base64)\b"
                r"|invoke-expression|\beval\s*\(", _I)),
    ("pipe to shell", re.compile(r"\|\s*(?:sh|bash|zsh)\b", _I)),
    ("delete command", re.compile(r"\brm\s+-", _I)),
    ("dangerous link scheme",
     re.compile(r"(?<![\w-])(?:javascript:(?=\S)|file:(?://|/|\\|[A-Za-z]:)"
                r"|data:(?:[a-z]+/[a-z0-9.+-]+|;|,))", _I)),
    ("YouTube redirect link", re.compile(r"youtube\.com/redirect\b", _I)),
    ("instruction override", re.compile("|".join(_OVERRIDE), _I)),
    ("system prompt mention", re.compile("|".join(_SYSTEM_PROMPT), _I)),
]


def _host(url: str) -> str:
    return re.sub(r"^https?://", "", url, flags=re.I).split("/")[0].split(":")[0].lower()


def scan(text: str) -> list[tuple[int, str]]:
    """``[(line number, message)]`` for every suspicious line of ``text``."""
    found: list[tuple[int, str]] = []
    for n, line in enumerate(text.splitlines(), start=1):
        for label, rx in SUSPICIOUS:
            if rx.search(line):
                found.append((n, f"{label}: {line.strip()[:120]}"))
        for url in URL_RE.findall(line):
            if url.startswith(REPO_URL) or _host(url) in YOUTUBE_HOSTS:
                continue
            found.append((n, f"link that is not YouTube: {url[:120]}"))
    return found
