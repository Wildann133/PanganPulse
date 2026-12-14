import pytest

from hitung_sus import summarize, sus_score


def test_sus_extremes_and_middle():
    assert sus_score([5, 1] * 5) == 100
    assert sus_score([1, 5] * 5) == 0
    assert sus_score([3] * 10) == 50
    with pytest.raises(ValueError):
        sus_score([6] * 10)


def test_summary_per_source():
    base = {f"q{i}": "3" for i in range(1, 11)}
    rows = [{"sumber": "A", "detik": "20", "berhasil": "ya", **base},
            {"sumber": "A", "detik": "40", "berhasil": "tidak", **base}]
    assert summarize(rows)["A"] == {"responden": 2, "berhasil_pct": 50, "median_detik": 30, "sus_rata2": 50}
