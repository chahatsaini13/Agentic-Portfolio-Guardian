import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from src.agents import market_intelligence_agent as mia


def test_auth_failure_marks_sentiment_unavailable_and_continues(monkeypatch):
    calls = {"n": 0}

    def boom(text):
        calls["n"] += 1
        raise OSError("401 Client Error: private repo, invalid token")

    monkeypatch.setattr(mia, "tag_sentiment", boom)
    news = [{"title": "a", "description": "x"}, {"title": "b", "description": "y"}]
    tagged = mia.tag_news_sentiment(news)
    assert [a["sentiment"] for a in tagged] == ["unavailable", "unavailable"]
    assert calls["n"] == 1  # no retry after the first failure
    assert mia.aggregate_sentiment(tagged) == "unavailable"


def test_unavailable_is_excluded_from_vote():
    tagged = [{"sentiment": "positive"}, {"sentiment": "unavailable"}]
    assert mia.aggregate_sentiment(tagged) == "positive"
