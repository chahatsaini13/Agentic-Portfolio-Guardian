import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import requests

from src import orchestrator


def test_thesis_node_records_http_error_and_continues(monkeypatch):
    def boom(ticker, thesis):
        raise requests.exceptions.HTTPError("500 Server Error")

    monkeypatch.setattr(orchestrator, "run_thesis_agent", boom)
    monkeypatch.setattr("src.agents.relevance_scorer.score_relevance", lambda a, b: 0.0)
    state = {
        "holdings": [{"ticker": "TCS.NS"}, {"ticker": "INFY.NS"}],
        "theses": {"TCS.NS": "t", "INFY.NS": "t"},
        "portfolio_health_result": None,
        "per_holding_results": {},
        "errors": [],
        "final_output": None,
    }
    out = orchestrator.thesis_node(state)
    assert [e["ticker"] for e in out["errors"]] == ["TCS.NS", "INFY.NS"]
    assert all("HTTPError" in e["error"] for e in out["errors"])
