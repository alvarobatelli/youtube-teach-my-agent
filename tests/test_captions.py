import pytest

from sources_helpers import fixture_text
from ytma_lib import captions


def test_fmt_and_parse_ts_roundtrip():
    assert captions.fmt_ts(0) == "0:00"
    assert captions.fmt_ts(307) == "5:07"
    assert captions.fmt_ts(3599) == "59:59"
    assert captions.fmt_ts(3600) == "1:00:00"
    assert captions.fmt_ts(3725.9) == "1:02:05"
    for seconds in (0, 59, 61, 3600, 3725, 36000):
        assert captions.parse_ts(captions.fmt_ts(seconds)) == seconds


@pytest.mark.parametrize("bad", ["", "12", "1:2:3:4", "a:bc", "1:5", "-1:00"])
def test_parse_ts_rejects(bad):
    with pytest.raises(ValueError):
        captions.parse_ts(bad)


def test_json3_skips_empty_and_newline_events():
    segments = captions.parse_json3(fixture_text("sample.json3"))
    texts = [t for _, t in segments]
    assert "Hello and welcome" in texts
    assert all(t.strip() for t in texts)
    assert len(segments) == 6  # the no-segs event and the "\n" event are gone
    assert segments[0][0] == pytest.approx(0.219)


def test_json3_blocks_unescape_and_collapse_growing_text():
    blocks = captions.blocks_from_text(fixture_text("sample.json3"))
    assert blocks == [
        (0, "Hello and welcome to this short lesson & demo today"),
        (31, "Second block starts here and keeps going"),
        (3725, "Much later, past one hour"),
    ]
    assert captions.format_transcript(blocks).splitlines()[2].startswith("[1:02:05] ")


def test_vtt_rolling_lines_appear_once():
    blocks = captions.blocks_from_text(fixture_text("sample.vtt"))
    assert blocks == [
        (0, "first line of speech second line third line >> ok"),
        (35, "A fresh block after thirty seconds"),
    ]


def test_srt_blocks_strip_tags():
    blocks = captions.blocks_from_text(fixture_text("sample.srt"))
    assert blocks == [(1, "Welcome to the course. First we install it."), (3665, "An hour later.")]


def test_detect_format():
    assert captions.detect_format(fixture_text("sample.json3")) == "json3"
    assert captions.detect_format(fixture_text("sample.vtt")) == "vtt"
    assert captions.detect_format(fixture_text("sample.srt")) == "srt"
    assert captions.detect_format("[0:00] hi there\n") == "txt"
    with pytest.raises(ValueError):
        captions.detect_format("just some words")


def test_transcript_text_roundtrip_and_continuation_lines():
    text = "[0:00] first part\nwrapped continuation\n\n[1:02:05] later\n"
    blocks = captions.parse_transcript(text)
    assert blocks == [(0, "first part wrapped continuation"), (3725, "later")]
    assert captions.parse_transcript(captions.format_transcript(blocks)) == blocks
    assert captions.blocks_from_text(text) == blocks


def test_block_boundary_is_thirty_seconds():
    segments = [(0.0, "a"), (29.9, "b"), (30.0, "c")]
    assert captions.build_blocks(segments) == [(0, "a b"), (30, "c")]


def test_empty_captions_raise():
    with pytest.raises(ValueError):
        captions.blocks_from_text('{"events": [{"tStartMs": 0}]}')


def test_count_words():
    assert captions.count_words([(0, "one two three"), (30, "four")]) == 4


def test_plain_repeats_are_dropped_but_distinct_short_lines_stay():
    segments = [(0, "I think so"), (2, "I think so"), (4, "so")]
    assert captions.dedupe(segments) == [(0, "I think so"), (4, "so")]


def test_a_longer_word_is_not_a_growing_prefix():
    # "the" then "theory": the second line only starts with the same letters, it does not extend the first
    assert captions.dedupe([(0, "the"), (2, "theory of change")]) == [(0, "the"), (2, "theory of change")]
    assert captions.build_blocks([(0, "the"), (2, "theory of change")]) == [(0, "the theory of change")]


def test_growing_lines_still_collapse_at_a_word_or_punctuation_boundary():
    assert captions.dedupe([(0, "so the"), (2, "so the theory")]) == [(0, "so the theory")]
    assert captions.dedupe([(0, "Hello"), (2, "Hello, world")]) == [(0, "Hello, world")]


def test_blocks_join_events_with_one_space():
    blocks = captions.build_blocks([(0, "alpha  "), (1, "  beta   gamma"), (2, "delta")])
    assert blocks == [(0, "alpha beta gamma delta")]
    vtt = "WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nthe\n\n00:00:01.000 --> 00:00:02.000\ntheory matters\n"
    assert captions.blocks_from_text(vtt) == [(0, "the theory matters")]
