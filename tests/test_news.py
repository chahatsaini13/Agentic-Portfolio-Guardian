import pytest

from src import orchestrator
from src.agents import early_warning_agent as ewa
from src.agents import news_fetcher as nf


@pytest.mark.parametrize("ticker,company,text", [
    ("HDFCBANK.NS", "HDFC Bank Limited", "HDFC Bank raises lending rates"),
    ("TCS.NS", "Tata Consultancy Services Limited", "TCS wins a large deal"),
    ("TMPV.NS", "Tata Motors Passenger Vehicles Limited", "Tata Motors EV sales rise"),
    ("SBIN.NS", "State Bank of India", "SBI cuts deposit rates"),
])
def test_matches_full_name_and_aliases(ticker, company, text):
    assert nf.mentions_company(text, ticker, company)


@pytest.mark.parametrize("ticker,company,text", [
    ("HDFCBANK.NS", "HDFC Bank Limited", "HDFC Life reports premium growth"),
    ("TCS.NS", "Tata Consultancy Services Limited", "Tata Steel cuts jobs"),
    ("TMPV.NS", "Tata Motors Passenger Vehicles Limited", "Tata Motors Commercial Vehicles sales up"),
    ("SBIN.NS", "State Bank of India", "SBI Life posts results"),
    ("ITC.NS", "ITC Limited", "Visit the Itc museum"),
    ("XYZ.NS", "Tata Power Company Limited", "Tata Chemicals expands"),
])
def test_rejects_other_companies(ticker, company, text):
    assert not nf.mentions_company(text, ticker, company)


@pytest.mark.parametrize("text,expected", [
    ("Tata Motors launches a new Nexon variant", True),
    ("Tata Motors Passenger Vehicles posts quarterly loss", True),
    ("TMPV shares slip", True),
    ("Tata Motors bags order for electric buses", False),
    ("Tata Motors raises truck prices", False),
    ("Tata Motors shares hit a record high", False),
])
def test_bare_tata_motors_needs_passenger_context(text, expected):
    # yfinance may return either legal name for TMPV.NS
    for company in ("Tata Motors Passenger Vehicles Limited", "Tata Motors Limited"):
        assert nf.mentions_company(text, "TMPV.NS", company) is expected


def test_early_warning_drops_irrelevant_news(monkeypatch):
    monkeypatch.setattr("src.agents.news_filter.score_relevance",
                        lambda a, text: 0.9 if "fraud" in text else 0.1)
    seen = []
    monkeypatch.setattr(ewa, "detect_flags", lambda news: seen.extend(news) or [])
    ewa.run_for_holding("X.NS", {"company": "X", "articles": [
        {"title": "fraud probe"}, {"title": "cricket score"}]})
    assert [a["title"] for a in seen] == ["fraud probe"]


def test_early_warning_keeps_news_if_model_fails(monkeypatch):
    def boom(a, b):
        raise OSError("no model")

    monkeypatch.setattr("src.agents.news_filter.score_relevance", boom)
    assert ewa.filter_relevant("X", [{"title": "a"}]) == [{"title": "a"}]


def test_news_fetched_once_and_shared(monkeypatch):
    calls, got = [], {}
    bundle = {"company": "TCS", "articles": []}

    def fake_fetch(ticker):
        calls.append(ticker)
        return bundle

    monkeypatch.setattr(orchestrator, "get_holding_news", fake_fetch)
    monkeypatch.setattr(orchestrator, "run_full_analysis", lambda *a, **k: {})
    monkeypatch.setattr(orchestrator, "_warm_up", lambda loader: None)
    monkeypatch.setattr(orchestrator, "run_thesis_agent",
                        lambda t, th, news=None: got.update(thesis=news) or {})
    monkeypatch.setattr(orchestrator, "run_market_intelligence",
                        lambda t, news=None: got.update(market=news) or {})
    monkeypatch.setattr(orchestrator, "run_early_warning",
                        lambda t, news=None: got.update(warning=news) or [])

    orchestrator.build_graph("unused.csv").invoke({
        "holdings": [{"ticker": "TCS.NS"}], "theses": {"TCS.NS": "t"}, "company_news": {},
        "portfolio_health_result": None, "per_holding_results": {}, "errors": [], "final_output": None,
    })
    assert calls == ["TCS.NS"]
    assert got == {"thesis": bundle, "market": bundle, "warning": bundle}
