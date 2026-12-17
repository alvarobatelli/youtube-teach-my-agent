import pytest

from ytma_lib import citations as cit


def test_parse_time_variants():
    assert cit.parse_time("0:05") == 5
    assert cit.parse_time("12:34") == 754
    assert cit.parse_time("75:10") == 4510
    assert cit.parse_time("1:05:30") == 3930
    for bad in ("1:99", "1:61:00", "7"):
        with pytest.raises(ValueError):
            cit.parse_time(bad)


def test_format_time_round_trip():
    assert cit.format_time(5) == "0:05"
    assert cit.format_time(754) == "12:34"
    assert cit.format_time(3930) == "1:05:30"
    for secs in (0, 59, 60, 3599, 3600, 86399):
        assert cit.parse_time(cit.format_time(secs)) == secs


def test_link():
    assert cit.link("AAAAAAAAAAA", 90) == "https://youtu.be/AAAAAAAAAAA?t=90"


def test_find_citations_with_and_without_quote():
    text = (
        'Intro [yt:AAAAAAAAAAA@0:30] "feed it twice a day" and more\n'
        "no tag here\n"
        "[yt:BBBBBBBBBBB@1:05:30] and [yt:CCCCCCCCCCC@2:00]\n"
    )
    found = cit.find_citations(text)
    assert [(c.video_id, c.seconds, c.quote, c.line) for c in found] == [
        ("AAAAAAAAAAA", 30, "feed it twice a day", 1),
        ("BBBBBBBBBBB", 3930, None, 3),
        ("CCCCCCCCCCC", 120, None, 3),
    ]


def test_find_citations_ignores_malformed_tags():
    text = "[yt:short@0:30] [yt:AAAAAAAAAAA@030] [yt:AAAAAAAAAAAA@0:30x] (yt:AAAAAAAAAAA@0:30)"
    ids = [c.video_id for c in cit.find_citations(text)]
    assert ids == []


def test_bad_stamp_is_marked_not_dropped():
    (c,) = cit.find_citations("[yt:AAAAAAAAAAA@1:99]")
    assert c.seconds == -1 and c.stamp == "1:99"


def test_split_rules_groups_citations_per_section():
    text = """# Topic

### Rule one
- Sources: [yt:AAAAAAAAAAA@0:30] "x y"
- more [yt:BBBBBBBBBBB@1:00]

### Rule two
- nothing cited

## Next section
[yt:CCCCCCCCCCC@0:10] belongs to no rule

### Rule three
```
### not a rule
```
- Sources: [yt:CCCCCCCCCCC@0:20]
"""
    rules = cit.split_rules(text)
    assert [r.title for r in rules] == ["Rule one", "Rule two", "Rule three"]
    assert [len(r.citations) for r in rules] == [2, 0, 1]
    assert rules[0].line == 3


def test_normalize_strips_case_accents_and_punctuation():
    assert cit.normalize("  Olá,  Mundo!! É   isso... ") == "ola mundo e isso"
    assert cit.normalize("Don't stop") == "don t stop"


BLOCKS = [
    (0, "welcome back today we talk about sourdough starters"),
    (30, "feed your starter twice a day with equal parts flour and water"),
    (200, "completely different words about rice and beans"),
]


def test_quote_score_exact_and_normalized():
    assert cit.quote_score("Feed your starter twice a day", BLOCKS, 30) == 1.0
    assert cit.quote_score("FEED, your starter -- twice a day!", BLOCKS, 30) == 1.0


def test_quote_score_tolerates_small_recognition_differences():
    score = cit.quote_score("feed your starter twice a day with equal parts of flour and water",
                            BLOCKS, 30)
    assert score >= cit.MATCH_THRESHOLD


def test_quote_score_fails_for_other_text_and_outside_window():
    assert cit.quote_score("always refrigerate the dough overnight", BLOCKS, 30) < cit.MATCH_THRESHOLD
    # text exists, but 170 s away from the cited time
    assert cit.quote_score("completely different words about rice and beans", BLOCKS, 30) < cit.MATCH_THRESHOLD
    assert cit.quote_score("completely different words about rice and beans", BLOCKS, 200) == 1.0


def test_quote_score_empty_inputs():
    assert cit.quote_score("", BLOCKS, 0) == 0.0
    assert cit.quote_score("anything", [], 0) == 0.0


def test_quote_check_exact_approximate_missing():
    assert cit.quote_check("feed your starter twice a day", BLOCKS, 30) == ("exact", 1.0)
    status, score = cit.quote_check(
        "feed your starter twice a day with equal parts of flour and water", BLOCKS, 30)
    assert status == "approximate" and cit.MATCH_THRESHOLD <= score < 1.0
    assert cit.quote_check("always refrigerate the dough overnight", BLOCKS, 30)[0] == "missing"
    assert cit.quote_check("", BLOCKS, 30) == ("missing", 0.0)


def test_one_changed_word_is_never_a_silent_pass():
    blocks = [(10, "please do use broad match when the budget is small")]
    assert cit.quote_check("do use broad match", blocks, 10)[0] == "exact"
    status, score = cit.quote_check("do not use broad match", blocks, 10)
    assert status == "approximate" and score >= cit.MATCH_THRESHOLD


def test_quote_without_spaces_matches_exactly():
    blocks = [(5, "今日はサワードウの作り方を説明します"), (35, "毎日二回えさをあげてください")]
    assert cit.quote_check("サワードウの作り方", blocks, 5)[0] == "exact"
    assert cit.quote_check("毎日、二回 えさを あげてください", blocks, 35)[0] == "exact"
    assert cit.quote_check("サワードウの作り方を変更します", blocks, 5)[0] in ("approximate", "missing")
    assert cit.quote_check("冷蔵庫で一週間寝かせてください", blocks, 5)[0] == "missing"


def test_typographic_quote_marks_are_read():
    text = ('[yt:AAAAAAAAAAA@0:30] “two words”\n[yt:AAAAAAAAAAA@0:31] „zwei Wörter“\n'
            '[yt:AAAAAAAAAAA@0:32] « deux mots »\n[yt:AAAAAAAAAAA@0:33] 「二語」\n'
            '[yt:AAAAAAAAAAA@0:34] "plain"\n[yt:AAAAAAAAAAA@0:35]\n')
    quotes = [c.quote for c in cit.find_citations(text)]
    assert quotes == ["two words", "zwei Wörter", "deux mots", "二語", "plain", None]


def test_parse_transcript_and_excerpt():
    text = "[0:00] first\nnoise line\n[1:05:00] later\n[0:45]  spaced\n"
    blocks = cit.parse_transcript(text)
    assert blocks == [(0, "first"), (3900, "later"), (45, "spaced")]
    assert cit.excerpt(blocks, 40) == "[0:45] spaced"
    assert cit.excerpt(blocks, 20) == "[0:00] first\n[0:45] spaced"
