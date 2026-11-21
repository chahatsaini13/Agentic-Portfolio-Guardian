import os, sys
import pandas as pd
import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
from backtest_fundamentals_pilot import (
    score_direction, contains_likely_split, classify_actual_outcome,
)


def make_series(values):
    idx = pd.bdate_range("2020-01-01", periods=len(values))
    return pd.Series(values, index=idx, dtype=float)


def test_score_direction_rules():
    assert score_direction("HOLDS", "GROWTH") == "correct"
    assert score_direction("HOLDS", "DECLINE") == "incorrect"
    assert score_direction("BROKEN", "DECLINE") == "correct"
    assert score_direction("BROKEN", "GROWTH") == "incorrect"
    assert score_direction("WEAKENING", "DECLINE") == "ambiguous_not_scored"
    assert score_direction("INSUFFICIENT_DATA", "GROWTH") == "not_scored_insufficient_data"
    assert score_direction("PARSE_ERROR", "GROWTH") == "unscored_parse_error"


def test_split_detected():
    s = make_series([100, 101, 102, 20, 20.5, 21])  # 5:1 split-like drop
    assert contains_likely_split(s, s.index[0], s.index[-1]) is True


def test_no_split_on_normal_moves_or_excluded_window():
    s = make_series([100, 101, 102, 20, 20.5, 21])
    assert contains_likely_split(s, s.index[3], s.index[-1]) is False  # window after the jump
    calm = make_series([100, 101, 99, 100, 102, 101])
    assert contains_likely_split(calm, calm.index[0], calm.index[-1]) is False


def test_classify_outcome_growth_decline_flat():
    n = 11 + 10
    growth = make_series([100] * 11 + [100 * 1.02 ** k for k in range(1, 11)])
    decline = make_series([100] * 11 + [100 * 0.98 ** k for k in range(1, 11)])
    flat = make_series([100] * n)
    cutoff = growth.index[10]
    assert classify_actual_outcome(growth, cutoff, 10)["actual_outcome"] == "GROWTH"
    assert classify_actual_outcome(decline, cutoff, 10)["actual_outcome"] == "DECLINE"
    assert classify_actual_outcome(flat, cutoff, 10)["actual_outcome"] == "FLAT"


def test_classify_raises_when_forward_history_short():
    s = make_series([100] * 12)
    with pytest.raises(ValueError):
        classify_actual_outcome(s, s.index[10], 10)
