"""Choosing the caption track: original language only, never a translated one."""

FORMAT_ORDER = ("json3", "vtt", "srt")


def _base(code):
    return str(code).lower().split("-")[0]


def video_language(info_dict, lang=None):
    code = lang or info_dict.get("language")
    return code.strip() if isinstance(code, str) and code.strip() else None


def _best_key(keys, code, base):
    """Exact language code first, then the bare base, then any regional variant."""
    keys = sorted(keys)
    low = {k: k.lower() for k in keys}
    for want in (code.lower(), base):
        for key in keys:
            if low[key] == want:
                return key
    return next((k for k in keys if _base(k) == base), None)


def _track(key, entries, source):
    return {"key": key, "lang": key.removesuffix("-orig"), "source": source, "entries": entries}


def _unambiguous(manual, origs):
    """Language unknown: only an unambiguous single track can be trusted."""
    one_m = next(iter(manual)) if len(manual) == 1 else None
    one_o = next(iter(origs)) if len(origs) == 1 else None
    if one_m and one_o and _base(one_m) != _base(one_o):
        return None
    if one_m:
        return _track(one_m, manual[one_m], "manual")
    return _track(one_o, origs[one_o], "auto-orig") if one_o else None


def pick_caption_track(info_dict, lang=None):
    """Original-language captions only: manual, else <lang>-orig, else the plain automatic key.

    The language is `lang` (the user's word), else what YouTube says. When YouTube
    does not say, a single -orig track is YouTube's own mark of the original and
    wins; otherwise `lang` decides; with neither, only a lone track is trusted.
    Never a translated track. Returns {key, lang, source, entries} or None.
    """
    manual = {k: v for k, v in (info_dict.get("subtitles") or {}).items() if v and k != "live_chat"}
    auto = {k: v for k, v in (info_dict.get("automatic_captions") or {}).items() if v}
    origs = {k: v for k, v in auto.items() if k.endswith("-orig")}
    code = video_language(info_dict, lang)
    if code is None:
        return _unambiguous(manual, origs)
    if video_language(info_dict) is None and len(origs) == 1:
        pick = _unambiguous(manual, origs)
        if pick:
            return pick
    base = _base(code)
    key = _best_key(manual, code, base)
    if key:
        return _track(key, manual[key], "manual")
    key = _best_key([k[:-5] for k in origs], code, base)
    if key:
        return _track(key + "-orig", origs[key + "-orig"], "auto-orig")
    if not origs:
        key = next((k for k in auto if k.lower() in (code.lower(), base)), None)
        if key:
            return _track(key, auto[key], "auto-orig")
    return None


def pick_format(entries):
    """Best parsable entry: json3, then vtt, then srt (must carry a url)."""
    for ext in FORMAT_ORDER:
        for entry in entries or []:
            if entry.get("ext") == ext and entry.get("url"):
                return entry
    return None
