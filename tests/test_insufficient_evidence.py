import pytest

from src.agents import investment_thesis_agent as ita

FULL = {"revenue_growth_pct": 5.0, "profit_margins_pct": 12.0}


@pytest.mark.parametrize("patch", [
    {"revenue_growth_pct": None}, {"profit_margins_pct": None}, {"profit_margins_pct": float("nan")},
])
def test_no_news_and_missing_number(patch):
    out = ita.insufficient_evidence("X.NS", {**FULL, **patch}, 42, 0)
    assert out["thesis_status"] == "INSUFFICIENT_EVIDENCE"
    assert "fetched: 42" in out["reasoning"]


@pytest.mark.parametrize("fundamentals, kept", [
    (FULL, 0),
    ({"revenue_growth_pct": 0.0, "profit_margins_pct": 0.0}, 0),
    ({"revenue_growth_pct": None, "profit_margins_pct": None}, 1),
])
def test_rule_does_not_fire(fundamentals, kept):
    assert ita.insufficient_evidence("X.NS", fundamentals, 42, kept) is None


def test_run_skips_the_llm_and_verification(monkeypatch):
    def no_llm(*a, **k):
        raise AssertionError("LLM must not be called")

    monkeypatch.setattr(ita, "fetch_fundamentals", lambda t: {"revenue_growth_pct": None})
    monkeypatch.setattr(ita, "filter_news_by_relevance", lambda *a, **k: [])
    monkeypatch.setattr(ita, "log_result", lambda *a, **k: None)
    monkeypatch.setattr(ita, "call_llm", no_llm)
    out = ita.run("X.NS", "thesis", news={"articles": []})
    assert out["thesis_status"] == "INSUFFICIENT_EVIDENCE"
    assert "evidence" not in out
