import threading

from src import orchestrator


def test_news_agents_run_at_the_same_time(monkeypatch):
    # Each agent waits for the other two. A sequential graph would break the barrier.
    barrier = threading.Barrier(3, timeout=5)

    def agent(value):
        def run(*args, **kwargs):
            barrier.wait()
            return value
        return run

    monkeypatch.setattr(orchestrator, "run_full_analysis", lambda *a, **k: {"ok": True})
    monkeypatch.setattr(orchestrator, "get_holding_news", lambda t: {"company": "X", "articles": []})
    monkeypatch.setattr(orchestrator, "_warm_up", lambda loader: None)
    monkeypatch.setattr(orchestrator, "run_thesis_agent", agent({"thesis_status": "HOLDS"}))
    monkeypatch.setattr(orchestrator, "run_market_intelligence", agent({"summary": "s"}))
    monkeypatch.setattr(orchestrator, "run_early_warning", agent([]))
    monkeypatch.setattr(orchestrator, "verify_holding", lambda t, r: {"status": "passed", "unsupported_count": 0})

    out = orchestrator.build_graph("unused.csv").invoke({
        "holdings": [{"ticker": "TCS.NS"}], "theses": {"TCS.NS": "t"}, "company_news": {},
        "portfolio_health_result": None, "per_holding_results": {}, "errors": [], "final_output": None,
    })

    assert out["errors"] == []
    assert set(out["per_holding_results"]["TCS.NS"]) >= {"thesis_agent", "market_intelligence", "early_warning"}
    assert out["final_output"]["portfolio_health"] == {"ok": True}
