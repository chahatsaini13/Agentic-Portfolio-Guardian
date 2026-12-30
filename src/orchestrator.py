"""
Orchestrator Agent - Portfolio Guardian
"""

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import TypedDict, Optional

import requests
from langgraph.graph import StateGraph, END

from src.agents.portfolio_health_agent import load_portfolio, run_full_analysis
from src.agents.investment_thesis_agent import run as run_thesis_agent
from src.agents.market_intelligence_agent import run_for_holding as run_market_intelligence
from src.agents.early_warning_agent import run_for_holding as run_early_warning
from src.agents.news_fetcher import get_holding_news

# Article titles contain characters such as the rupee sign; a redirected stdout on Windows
# defaults to cp1252 and would raise UnicodeEncodeError from print().
for _s in (sys.stdout, sys.stderr):
    if hasattr(_s, "reconfigure"):
        _s.reconfigure(encoding="utf-8", errors="replace")

THESES_PATH = "data/theses.json"

# How many holdings are processed at the same time inside each agent node.
# Most of the per-holding time is waiting (NewsAPI, yfinance, the LLM), so
# overlapping holdings is faster. Set GUARDIAN_MAX_WORKERS=1 for the old,
# strictly sequential behaviour.
MAX_WORKERS = max(1, int(os.environ.get("GUARDIAN_MAX_WORKERS", "4")))


def _warm_up(loader):
    """Load a lazily-created model once, before the worker threads start, so
    that every thread does not try to load the same model at the same time.
    Any failure is ignored here: the same error is then reported per holding
    exactly as before."""
    try:
        loader()
    except Exception:
        pass


def _gather(jobs, fn):
    """Run fn(ticker, *args) for every (ticker, *args) in jobs, up to
    MAX_WORKERS at a time. Returns {ticker: (result, exception)}. Results are
    applied to the shared state by the caller, in the main thread, in holding
    order, so the state is never modified from two threads."""
    out = {}
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {job[0]: pool.submit(fn, *job) for job in jobs}
        for ticker, fut in futures.items():
            try:
                out[ticker] = (fut.result(), None)
            except Exception as e:  # noqa: BLE001 - classified by the caller
                out[ticker] = (None, e)
    return out


class PortfolioGuardianState(TypedDict):
    holdings: list
    theses: dict
    company_news: dict
    portfolio_health_result: Optional[dict]
    per_holding_results: dict
    errors: list
    final_output: Optional[dict]


def load_theses(path: str = THESES_PATH) -> dict:
    try:
        with open(path) as f:
            return json.load(f)
    except FileNotFoundError:
        print(f"[warn] {path} not found - thesis_node will skip every holding.")
        return {}


def make_portfolio_health_node(filepath: str, fetch_prices: bool = True, fetch_market: bool = True):
    def node(state: PortfolioGuardianState) -> PortfolioGuardianState:
        print("[orchestrator] portfolio_health_node: running full analysis ...")
        try:
            result = run_full_analysis(filepath, fetch_prices=fetch_prices, fetch_market=fetch_market)
        except Exception as e:
            print(f"[orchestrator] portfolio_health_node failed: {e}")
            state["errors"].append({"node": "portfolio_health_node", "ticker": None, "error": str(e)})
            state["portfolio_health_result"] = None
            return state

        state["portfolio_health_result"] = result
        print("[orchestrator] portfolio_health_node: done.")
        return state
    return node


def news_fetch_node(state: PortfolioGuardianState) -> PortfolioGuardianState:
    print("[orchestrator] news_fetch_node: fetching news once per holding ...")
    done = _gather([(h["ticker"],) for h in state["holdings"]], get_holding_news)
    for h in state["holdings"]:
        ticker = h["ticker"]
        bundle, exc = done[ticker]
        if exc is not None:
            print(f"  [error] {ticker}: news fetch failed - {exc}")
            state["errors"].append({"node": "news_fetch_node", "ticker": ticker, "error": f"{type(exc).__name__}: {exc}"})
            # an empty bundle stops the three agents from each retrying
            bundle = {"company": ticker.split(".")[0], "articles": []}
        state["company_news"][ticker] = bundle
    print("[orchestrator] news_fetch_node: done.")
    return state


def _news_args(state, ticker):
    bundle = state.get("company_news", {}).get(ticker)
    return (bundle,) if bundle else ()


def _thesis_job(ticker, thesis, news=None):
    print(f"  [running] {ticker} ...")
    return run_thesis_agent(ticker, thesis, **({"news": news} if news else {}))


def thesis_node(state: PortfolioGuardianState) -> PortfolioGuardianState:
    print("[orchestrator] thesis_node: running investment thesis agent per holding ...")
    from src.agents.relevance_scorer import score_relevance
    _warm_up(lambda: score_relevance("warm up", "warm up"))

    jobs = []
    for h in state["holdings"]:
        thesis = state["theses"].get(h["ticker"])
        if thesis:
            jobs.append((h["ticker"], thesis, *_news_args(state, h["ticker"])))
    done = _gather(jobs, _thesis_job)

    for h in state["holdings"]:
        ticker = h["ticker"]
        if ticker not in done:
            print(f"  [skip] {ticker}: no thesis found in theses.json")
            state["errors"].append({"node": "thesis_node", "ticker": ticker, "error": "no thesis on file"})
            continue

        result, exc = done[ticker]
        if exc is None:
            state["per_holding_results"].setdefault(ticker, {})["thesis_agent"] = result
        elif isinstance(exc, requests.exceptions.ConnectionError):
            print(f"  [error] {ticker}: could not reach Ollama - {exc}")
            state["errors"].append({"node": "thesis_node", "ticker": ticker, "error": f"ConnectionError: {exc}"})
        elif isinstance(exc, ValueError):
            print(f"  [error] {ticker}: {exc}")
            state["errors"].append({"node": "thesis_node", "ticker": ticker, "error": f"ValueError: {exc}"})
        else:
            print(f"  [error] {ticker}: {type(exc).__name__}: {exc}")
            state["errors"].append({"node": "thesis_node", "ticker": ticker, "error": f"{type(exc).__name__}: {exc}"})

    print("[orchestrator] thesis_node: done.")
    return state


def _market_job(ticker, news=None):
    print(f"  [running] {ticker} ...")
    return run_market_intelligence(ticker, news)


def market_intelligence_node(state: PortfolioGuardianState) -> PortfolioGuardianState:
    print("[orchestrator] market_intelligence_node: running market intelligence agent per holding ...")
    from src.agents.sentiment_tagger import tag_sentiment
    _warm_up(lambda: tag_sentiment("warm up"))

    done = _gather([(h["ticker"], *_news_args(state, h["ticker"])) for h in state["holdings"]], _market_job)
    for h in state["holdings"]:
        ticker = h["ticker"]
        result, exc = done[ticker]
        if exc is None:
            state["per_holding_results"].setdefault(ticker, {})["market_intelligence"] = result
        elif isinstance(exc, requests.exceptions.ConnectionError):
            print(f"  [error] {ticker}: could not reach a required service - {exc}")
            state["errors"].append({"node": "market_intelligence_node", "ticker": ticker, "error": f"ConnectionError: {exc}"})
        else:
            print(f"  [error] {ticker}: {exc}")
            state["errors"].append({"node": "market_intelligence_node", "ticker": ticker, "error": f"{type(exc).__name__}: {exc}"})

    print("[orchestrator] market_intelligence_node: done.")
    return state


def _early_warning_job(ticker, news=None):
    print(f"  [running] {ticker} ...")
    return run_early_warning(ticker, news)


def early_warning_node(state: PortfolioGuardianState) -> PortfolioGuardianState:
    print("[orchestrator] early_warning_node: running early warning agent per holding ...")
    from src.agents.redflag_detector import redflag_score
    _warm_up(lambda: redflag_score("warm up"))
    from src.agents.relevance_scorer import score_relevance
    _warm_up(lambda: score_relevance("warm up", "warm up"))

    done = _gather([(h["ticker"], *_news_args(state, h["ticker"])) for h in state["holdings"]], _early_warning_job)
    for h in state["holdings"]:
        ticker = h["ticker"]
        alerts, exc = done[ticker]
        if exc is None:
            state["per_holding_results"].setdefault(ticker, {})["early_warning"] = alerts
        elif isinstance(exc, requests.exceptions.ConnectionError):
            print(f"  [error] {ticker}: could not reach a required service - {exc}")
            state["errors"].append({"node": "early_warning_node", "ticker": ticker, "error": f"ConnectionError: {exc}"})
        else:
            print(f"  [error] {ticker}: {exc}")
            state["errors"].append({"node": "early_warning_node", "ticker": ticker, "error": f"{type(exc).__name__}: {exc}"})

    print("[orchestrator] early_warning_node: done.")
    return state


def merge_node(state: PortfolioGuardianState) -> PortfolioGuardianState:
    print("[orchestrator] merge_node: combining all agent outputs ...")
    per_holding = []
    for h in state["holdings"]:
        ticker = h["ticker"]
        results = state["per_holding_results"].get(ticker, {})

        thesis_result = results.get("thesis_agent") or {}
        market_result = results.get("market_intelligence") or {}
        early_warning_alerts = results.get("early_warning") or []

        per_holding.append({
            "ticker": ticker,
            "thesis_status": thesis_result.get("thesis_status"),
            "thesis_reasoning": thesis_result.get("reasoning"),
            "market_sentiment": market_result.get("overall_sentiment"),
            "market_summary": market_result.get("summary"),
            "news_items": market_result.get("news_items") or [],
            "redflag_alerts": early_warning_alerts,
        })

    state["final_output"] = {
        "portfolio_health": state["portfolio_health_result"],
        "per_holding": per_holding,
    }

    print("[orchestrator] merge_node: done.")
    return state

def build_graph(filepath: str, fetch_prices: bool = True, fetch_market: bool = True):
    graph = StateGraph(PortfolioGuardianState)
    graph.add_node("portfolio_health_node", make_portfolio_health_node(filepath, fetch_prices, fetch_market))
    graph.add_node("news_fetch_node", news_fetch_node)
    graph.add_node("thesis_node", thesis_node)
    graph.add_node("market_intelligence_node", market_intelligence_node)
    graph.add_node("early_warning_node", early_warning_node)
    graph.add_node("merge_node", merge_node)

    graph.set_entry_point("portfolio_health_node")
    graph.add_edge("portfolio_health_node", "news_fetch_node")
    graph.add_edge("news_fetch_node", "thesis_node")
    graph.add_edge("thesis_node", "market_intelligence_node")
    graph.add_edge("market_intelligence_node", "early_warning_node")
    graph.add_edge("early_warning_node", "merge_node")
    graph.add_edge("merge_node", END)

    return graph.compile()


def run(filepath: str, limit: int = None, fetch_prices: bool = True, fetch_market: bool = True,
        theses_path: str = THESES_PATH) -> PortfolioGuardianState:
    holdings = load_portfolio(filepath)
    if limit:
        holdings = holdings[:limit]
    theses = load_theses(theses_path)

    initial_state: PortfolioGuardianState = {
        "holdings": holdings,
        "theses": theses,
        "company_news": {},
        "portfolio_health_result": None,
        "per_holding_results": {},
        "errors": [],
        "final_output": None,
    }

    app = build_graph(filepath, fetch_prices=fetch_prices, fetch_market=fetch_market)
    return app.invoke(initial_state)


def main():
    parser = argparse.ArgumentParser(description="Portfolio Guardian Orchestrator (Week 7)")
    parser.add_argument("--file", default="data/sample_portfolio.csv")
    parser.add_argument("--limit", type=int, default=None,
                        help="Only run thesis_node on the first N holdings. Omit for all holdings.")
    parser.add_argument("--no-prices", action="store_true")
    parser.add_argument("--no-market", action="store_true")
    args = parser.parse_args()

    final_state = run(
        args.file, limit=args.limit,
        fetch_prices=not args.no_prices, fetch_market=not args.no_market,
    )

    print("\n" + "=" * 60)
    print("ORCHESTRATOR RESULT")
    print("=" * 60)
    print(f"portfolio_health_result: {'present' if final_state['portfolio_health_result'] else 'MISSING'}")
    print(f"per_holding_results tickers: {list(final_state['per_holding_results'].keys())}")
    print(f"errors: {len(final_state['errors'])}")
    for e in final_state["errors"]:
        print(f"  - [{e['node']}] {e.get('ticker')}: {e['error']}")

    print("\nFinal merged output:")
    print(json.dumps(final_state["final_output"], indent=2, default=str))


if __name__ == "__main__":
    main()