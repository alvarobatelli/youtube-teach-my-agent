from ytma_lib import estimate


def test_one_hour_video():
    assert estimate.read_tokens(3600) == 11880
    assert estimate.est_tokens(3600) == 11880 + 1500


def test_unknown_duration_uses_words_then_note_only():
    assert estimate.est_tokens(None, 1000) == 1400 + 1500
    assert estimate.est_tokens(None, None) == 1500


def test_totals():
    videos = [{"duration_s": 1800}, {"duration_s": 5400}, {"duration_s": None}]
    result = estimate.totals(videos)
    assert result["count"] == 3
    assert result["hours"] == 2.0
    assert result["est_tokens"] == round(1800 * 3.3) + round(5400 * 3.3) + 3 * 1500
    assert estimate.totals([]) == {"count": 0, "hours": 0.0, "est_tokens": 0}
