"""
Orchestrator Agent - Portfolio Guardian
"""

import argparse
import json
import operator
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated, TypedDict, Optional

import requests
from langgraph.graph import StateGraph, START, END

from src.agents.portfolio_health_agent import load_portfolio, run_full_analysis
from src.agents.investment_thesis_agent import run as run_thesis_agent
from src.agents.market_intelligence_agent import run_for_holding as run_market_intelligence
from src.agents.early_warning_agent import run_for_holding as run_early_warning
from src.agents.news_fetcher import get_holding_news
from src.agents.verification_agent import verify_holding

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


def _merge_results(old: dict, new: dict) -> dict:
    """Combine the per-holding results written by agents that run at the same time."""
    merged = {ticker: dict(results) for ticker, results in old.items()}
    for ticker, results in new.items():
        merged.setdefault(ticker, {}).update(results)
    return merged


# Nodes return only what they changed. The annotated keys are written by several
# parallel nodes, so LangGraph needs to be told how to combine them.
class PortfolioGuardianState(TypedDict):
    holdings: list
    theses: dict
    company_news: dict
    portfolio_health_result: Optional[dict]
    per_holding_results: Annotated[dict, _merge_results]
    errors: Annotated[list, operator.add]
    verification: dict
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
            return {"portfolio_health_result": None,
                    "errors": [{"node": "portfolio_health_node", "ticker": None, "error": str(e)}]}

        print("[orchestrator] portfolio_health_node: done.")
        return {"portfolio_health_result": result}
    return node


def _load_models():
    """Load the three local models before the agents start, so parallel agents
    never try to load the same model at once."""
    from src.agents.relevance_scorer import score_relevance
    from src.agents.sentiment_tagger import tag_sentiment
    from src.agents.redflag_detector import redflag_score
    _warm_up(lambda: score_relevance("warm up", "warm up"))
    _warm_up(lambda: tag_sentiment("warm up"))
    _warm_up(lambda: redflag_score("warm up"))


def news_fetch_node(state: PortfolioGuardianState) -> dict:
    print("[orchestrator] news_fetch_node: fetching news once per holding ...")
    done = _gather([(h["ticker"],) for h in state["holdings"]], get_holding_news)
    company_news, errors = {}, []
    for h in state["holdings"]:
        ticker = h["ticker"]
        bundle, exc = done[ticker]
        if exc is not None:
            print(f"  [error] {ticker}: news fetch failed - {exc}")
            errors.append({"node": "news_fetch_node", "ticker": ticker, "error": f"{type(exc).__name__}: {exc}"})
            # an empty bundle stops the three agents from each retrying
            bundle = {"company": ticker.split(".")[0], "articles": []}
        company_news[ticker] = bundle
    _load_models()
    print("[orchestrator] news_fetch_node: done.")
    return {"company_news": company_news, "errors": errors}


def _news_args(state, ticker):
    bundle = state.get("company_news", {}).get(ticker)
    return (bundle,) if bundle else ()


def _thesis_job(ticker, thesis, news=None):
    print(f"  [running] {ticker} ...")
    return run_thesis_agent(ticker, thesis, **({"news": news} if news else {}))


def thesis_node(state: PortfolioGuardianState) -> dict:
    results, errors = {}, []
    print("[orchestrator] thesis_node: running investment thesis agent per holding ...")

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
            errors.append({"node": "thesis_node", "ticker": ticker, "error": "no thesis on file"})
            continue

        result, exc = done[ticker]
        if exc is None:
            results[ticker] = {"thesis_agent": result}
        elif isinstance(exc, requests.exceptions.ConnectionError):
            print(f"  [error] {ticker}: could not reach Ollama - {exc}")
            errors.append({"node": "thesis_node", "ticker": ticker, "error": f"ConnectionError: {exc}"})
        elif isinstance(exc, ValueError):
            print(f"  [error] {ticker}: {exc}")
            errors.append({"node": "thesis_node", "ticker": ticker, "error": f"ValueError: {exc}"})
        else:
            print(f"  [error] {ticker}: {type(exc).__name__}: {exc}")
            errors.append({"node": "thesis_node", "ticker": ticker, "error": f"{type(exc).__name__}: {exc}"})

    print("[orchestrator] thesis_node: done.")
    return {"per_holding_results": results, "errors": errors}


def _market_job(ticker, news=None):
    print(f"  [running] {ticker} ...")
    return run_market_intelligence(ticker, news)


def market_intelligence_node(state: PortfolioGuardianState) -> dict:
    results, errors = {}, []
    print("[orchestrator] market_intelligence_node: running market intelligence agent per holding ...")

    done = _gather([(h["ticker"], *_news_args(state, h["ticker"])) for h in state["holdings"]], _market_job)
    for h in state["holdings"]:
        ticker = h["ticker"]
        result, exc = done[ticker]
        if exc is None:
            results[ticker] = {"market_intelligence": result}
        elif isinstance(exc, requests.exceptions.ConnectionError):
            print(f"  [error] {ticker}: could not reach a required service - {exc}")
            errors.append({"node": "market_intelligence_node", "ticker": ticker, "error": f"ConnectionError: {exc}"})
        else:
            print(f"  [error] {ticker}: {exc}")
            errors.append({"node": "market_intelligence_node", "ticker": ticker, "error": f"{type(exc).__name__}: {exc}"})

    print("[orchestrator] market_intelligence_node: done.")
    return {"per_holding_results": results, "errors": errors}


def _early_warning_job(ticker, news=None):
    print(f"  [running] {ticker} ...")
    return run_early_warning(ticker, news)


def early_warning_node(state: PortfolioGuardianState) -> dict:
    results, errors = {}, []
    print("[orchestrator] early_warning_node: running early warning agent per holding ...")

    done = _gather([(h["ticker"], *_news_args(state, h["ticker"])) for h in state["holdings"]], _early_warning_job)
    for h in state["holdings"]:
        ticker = h["ticker"]
        alerts, exc = done[ticker]
        if exc is None:
            results[ticker] = {"early_warning": alerts}
        elif isinstance(exc, requests.exceptions.ConnectionError):
            print(f"  [error] {ticker}: could not reach a required service - {exc}")
            errors.append({"node": "early_warning_node", "ticker": ticker, "error": f"ConnectionError: {exc}"})
        else:
            print(f"  [error] {ticker}: {exc}")
            errors.append({"node": "early_warning_node", "ticker": ticker, "error": f"{type(exc).__name__}: {exc}"})

    print("[orchestrator] early_warning_node: done.")
    return {"per_holding_results": results, "errors": errors}


def verification_node(state: PortfolioGuardianState) -> dict:
    print("[orchestrator] verification_node: checking agent outputs ...")
    jobs = [(h["ticker"], state["per_holding_results"].get(h["ticker"], {})) for h in state["holdings"]]
    done = _gather(jobs, verify_holding)
    verification, errors = {}, []
    for ticker, (result, exc) in done.items():
        if exc is None:
            verification[ticker] = result
        else:
            print(f"  [error] {ticker}: verification failed - {exc}")
            errors.append({"node": "verification_node", "ticker": ticker, "error": f"{type(exc).__name__}: {exc}"})
    print("[orchestrator] verification_node: done.")
    return {"verification": verification, "errors": errors}


def merge_node(state: PortfolioGuardianState) -> dict:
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
            "verification": state.get("verification", {}).get(ticker),
        })

    final_output = {
        "portfolio_health": state["portfolio_health_result"],
        "per_holding": per_holding,
        "unsupported_claims": sum((h["verification"] or {}).get("unsupported_count", 0) for h in per_holding),
    }

    print("[orchestrator] merge_node: done.")
    return {"final_output": final_output}

def build_graph(filepath: str, fetch_prices: bool = True, fetch_market: bool = True):
    graph = StateGraph(PortfolioGuardianState)
    graph.add_node("portfolio_health_node", make_portfolio_health_node(filepath, fetch_prices, fetch_market))
    graph.add_node("news_fetch_node", news_fetch_node)
    graph.add_node("thesis_node", thesis_node)
    graph.add_node("market_intelligence_node", market_intelligence_node)
    graph.add_node("early_warning_node", early_warning_node)
    graph.add_node("verification_node", verification_node)
    graph.add_node("merge_node", merge_node)

    # Portfolio health needs no news, so it starts together with the news fetch.
    # The three news agents then run at the same time. Verification waits for all four.
    graph.add_edge(START, "portfolio_health_node")
    graph.add_edge(START, "news_fetch_node")
    agents = ["thesis_node", "market_intelligence_node", "early_warning_node"]
    for agent in agents:
        graph.add_edge("news_fetch_node", agent)
    graph.add_edge(["portfolio_health_node", *agents], "verification_node")
    graph.add_edge("verification_node", "merge_node")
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
        "verification": {},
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