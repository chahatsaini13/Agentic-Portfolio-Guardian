"""Where does a full analysis spend its time?

Runs the real pipeline on the first N holdings and prints, for every
orchestrator node, the wall-clock time and how much of it was spent in LLM
calls and in NewsAPI requests. Whatever is left is yfinance, embedding models
and plain Python.

It changes nothing: no files are written, no results are saved.

    python scripts/profile_run.py                 # first 2 holdings, 1 worker
    python scripts/profile_run.py --limit 4
    python scripts/profile_run.py --workers 4     # compare with parallel mode

Needs the same setup as a normal run (Ollama or the hosted LLM, NewsAPI key).
Multiply the total by (holdings / limit) for a rough full-run estimate; the
Portfolio Health step is a fixed cost and should not be multiplied.
"""

import argparse
import os
import sys
import threading
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

_lock = threading.Lock()
_acc = {"node": None, "llm_s": 0.0, "llm_n": 0, "news_s": 0.0, "news_n": 0}


def _timed_call(fn, kind):
    def wrapper(*args, **kwargs):
        t0 = time.perf_counter()
        try:
            return fn(*args, **kwargs)
        finally:
            dt = time.perf_counter() - t0
            with _lock:
                _acc[f"{kind}_s"] += dt
                _acc[f"{kind}_n"] += 1
    wrapper.__name__ = getattr(fn, "__name__", "wrapped")
    return wrapper


def install_timers(orchestrator, rows):
    """Wrap the orchestrator steps, every agent's call_llm and requests.get."""
    import requests
    from src.agents import (early_warning_agent, investment_thesis_agent,
                            market_intelligence_agent, portfolio_health_agent)

    for mod in (early_warning_agent, investment_thesis_agent,
                market_intelligence_agent, portfolio_health_agent):
        if hasattr(mod, "call_llm"):
            mod.call_llm = _timed_call(mod.call_llm, "llm")
    requests.get = _timed_call(requests.get, "news")

    def wrap_step(name, fn):
        def step(*args, **kwargs):
            with _lock:
                for k in ("llm_s", "llm_n", "news_s", "news_n"):
                    _acc[k] = 0
            t0 = time.perf_counter()
            try:
                return fn(*args, **kwargs)
            finally:
                wall = time.perf_counter() - t0
                with _lock:
                    rows.append((name, wall, _acc["llm_n"], _acc["llm_s"],
                                 _acc["news_n"], _acc["news_s"]))
        return step

    orchestrator.run_full_analysis = wrap_step("portfolio_health", orchestrator.run_full_analysis)
    orchestrator.thesis_node = wrap_step("thesis", orchestrator.thesis_node)
    orchestrator.market_intelligence_node = wrap_step("market_intelligence", orchestrator.market_intelligence_node)
    orchestrator.early_warning_node = wrap_step("early_warning", orchestrator.early_warning_node)


def print_table(rows, total_wall):
    print("\n" + "=" * 78)
    print(f"{'step':<22}{'wall s':>8}{'LLM n':>7}{'LLM s':>8}{'news n':>8}{'news s':>8}{'other s':>9}")
    print("-" * 78)
    llm_total = 0.0
    for name, wall, ln, ls, nn, ns in rows:
        other = max(0.0, wall - ls - ns)
        print(f"{name:<22}{wall:>8.1f}{ln:>7}{ls:>8.1f}{nn:>8}{ns:>8.1f}{other:>9.1f}")
        llm_total += ls
    print("-" * 78)
    print(f"{'TOTAL wall time':<22}{total_wall:>8.1f}")
    if total_wall > 0:
        print(f"LLM calls are about {100 * llm_total / total_wall:.0f}% of the total wall time.")
    print("(With --workers above 1 the LLM and news columns add up the busy time of "
          "all threads, so they can exceed wall time.)")
    print("=" * 78)


def main():
    parser = argparse.ArgumentParser(description="Profile where a full analysis spends its time")
    parser.add_argument("--file", default="data/sample_portfolio.csv")
    parser.add_argument("--limit", type=int, default=2, help="profile only the first N holdings")
    parser.add_argument("--workers", type=int, default=1, help="GUARDIAN_MAX_WORKERS for this run")
    args = parser.parse_args()

    os.environ["GUARDIAN_MAX_WORKERS"] = str(args.workers)
    from src import orchestrator

    rows = []
    install_timers(orchestrator, rows)
    print(f"Profiling {args.limit} holding(s) from {args.file} with {args.workers} worker(s) ...")
    t0 = time.perf_counter()
    state = orchestrator.run(args.file, limit=args.limit)
    total = time.perf_counter() - t0

    print_table(rows, total)
    print(f"errors during the run: {len(state['errors'])}")
    for e in state["errors"]:
        print(f"  - [{e['node']}] {e.get('ticker')}: {e['error']}")


if __name__ == "__main__":
    main()
