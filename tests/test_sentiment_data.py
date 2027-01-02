import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from prepare_sentiment_data import fiqa_label, headline_key, split_of


def test_fiqa_mapping_boundaries():
    assert [fiqa_label(s) for s in (-1, -0.101, -0.1, 0, 0.099, 0.1, 1)] == [
        "negative", "negative", "neutral", "neutral", "neutral", "positive", "positive"]


def test_templated_headlines_share_a_split():
    a = headline_key("MMTC Q2 net loss at Rs 10.4 crore")
    b = headline_key("MMTC Q3 net loss at Rs 7 crore!")
    assert a == b and split_of(a) == split_of(b)
