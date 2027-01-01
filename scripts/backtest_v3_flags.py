"""Backtest v3: v2 case selection, but threshold flags are computed in Python and
passed to the model as facts. NEW script and NEW result files; v2 is untouched.
One run per case at temperature 0 (v2 did 3 runs). Fundamentals-only, small sample."""
import argparse, glob, json, os, random, re, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from backtest_fundamentals_pilot import (
    load_price_series, compute_features_at_cutoff, classify_actual_outcome,
    build_backtest_prompt,
)
from src.llm_client import call_llm


def select_cases(data_dir, n, seed, lookback, forward):  # copied unchanged from backtest_v2.py
    rng = random.Random(seed)
    tickers = sorted(os.path.splitext(os.path.basename(p))[0]
                     for p in glob.glob(os.path.join(data_dir, "*.csv")))
    rng.shuffle(tickers)
    cases, skipped, attempted = [], Counter(), 0
    for t in tickers:
        if len(cases) >= n:
            break
        attempted += 1
        try:
            s = load_price_series(data_dir, t)
        except Exception:
            skipped["load_error"] += 1
            continue
        if len(s) < lookback + forward + 1:
            skipped["short_history"] += 1
            continue
        i = rng.randint(lookback, len(s) - forward - 1)
        cutoff = s.index[i]
        try:
            feats = compute_features_at_cutoff(s, cutoff, lookback)
            out = classify_actual_outcome(s, cutoff, forward)
        except ValueError as e:
            skipped["split_artifact" if "split" in str(e) else "insufficient_history"] += 1
            continue
        if feats["lookback_days_actual"] < lookback:
            skipped["lookback_lt_252"] += 1
            continue
        cases.append({"ticker": t, "cutoff": cutoff.date().isoformat(),
                      "features": feats, "fwd_return": out["forward_return"],
                      "outcome": out["actual_outcome"]})
    return cases, attempted, dict(skipped)


def recover(raw):
    m = re.search(r'"thesis_status"\s*:\s*"(HOLDS|WEAKENING|BROKEN|INSUFFICIENT_DATA)"', raw or "")
    return m.group(1) if m else None


def facts_block(feats):
    r = feats["trailing_cumulative_return"]
    yn = lambda b: "YES" if b else "NO"
    return ("\n\nPRECOMPUTED FACTS (calculated in code; treat as correct, do not recompute):\n"
            f"- trailing return over the lookback window: {r * 100:.1f}%\n"
            f"- trailing return is below -30%: {yn(r < -0.30)}\n"
            f"- max drawdown is below -40%: {yn(feats['max_drawdown'] < -0.40)}\n")


def read_rows(log_path):
    if not os.path.exists(log_path):
        return []
    with open(log_path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def check_resume(cases, log_path):
    """Logged rows must be exactly the first N selected cases, with the same returns.
    Fails if the price data differs from the data used for the earlier run."""
    rows = read_rows(log_path)
    if len(rows) > len(cases):
        raise SystemExit(f"RESUME CHECK FAILED: log has {len(rows)} rows, only {len(cases)} cases selected")
    for n, (r, c) in enumerate(zip(rows, cases), 1):
        same = (r["ticker"] == c["ticker"] and r["cutoff"] == c["cutoff"]
                and abs(r["trailing_return"] - c["features"]["trailing_cumulative_return"]) < 1e-9
                and abs(r["fwd_return"] - c["fwd_return"]) < 1e-9)
        if not same:
            raise SystemExit(f"RESUME CHECK FAILED at row {n}: log has {r['ticker']} @ {r['cutoff']}, "
                             f"selection gives {c['ticker']} @ {c['cutoff']}. Is the price data the same?")
        if r.get("error"):
            raise SystemExit(f"RESUME CHECK FAILED at row {n}: it holds an LLM error and would not be retried")
    return len(rows)


def run_llm(cases, log_path):
    done = check_resume(cases, log_path)
    os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as f:
        for k, c in enumerate(cases[done:], done + 1):
            print(f"[{k}/{len(cases)}] {c['ticker']} @ {c['cutoff']}", flush=True)
            prompt = build_backtest_prompt(c["ticker"], c["features"]) + facts_block(c["features"])
            try:
                raw = call_llm(prompt, json_mode=True, temperature=0.0, num_predict=400)
            except Exception as e:
                # write nothing, so this case is retried on the next run
                raise SystemExit(f"LLM call failed, stopped at case {k}: {e}")
            f.write(json.dumps({"ticker": c["ticker"], "cutoff": c["cutoff"],
                                "trailing_return": c["features"]["trailing_cumulative_return"],
                                "fwd_return": c["fwd_return"], "outcome": c["outcome"],
                                "raw": raw, "error": None, "verdict": recover(raw)}) + "\n")
            f.flush()


def summarize(cases_or_rows, log_path):
    rows = read_rows(log_path)
    base = rows if rows else [{"trailing_return": c["features"]["trailing_cumulative_return"],
                               "outcome": c["outcome"], "verdict": None} for c in cases_or_rows]
    usable = [r for r in base if r["outcome"] in ("GROWTH", "DECLINE")]
    pct = lambda a, b: f"{a / b:.3f} ({a}/{b})" if b else "n/a"
    print("\n" + "=" * 60 + "\nBACKTEST V3 (flags) SUMMARY - EXPLORATORY\n" + "=" * 60)
    print("cases:", len(base), "usable GROWTH/DECLINE:", len(usable))
    hold = lambda rs: sum(1 for r in rs if r["outcome"] == "GROWTH")
    dec = lambda rs: sum(1 for r in rs if r["outcome"] == "DECLINE")
    rule = lambda rs: sum(1 for r in rs if (r["trailing_return"] > 0) == (r["outcome"] == "GROWTH"))
    print("ALL USABLE   always-HOLDS", pct(hold(usable), len(usable)),
          "| always-DECLINE", pct(dec(usable), len(usable)), "| trailing rule", pct(rule(usable), len(usable)))
    if not rows:
        return
    print("verdict counts:", dict(Counter(r["verdict"] or "NO_VERDICT" for r in rows)))
    scored = [r for r in usable if r["verdict"] in ("HOLDS", "BROKEN")]
    ok = lambda r: (r["verdict"] == "HOLDS" and r["outcome"] == "GROWTH") or \
                   (r["verdict"] == "BROKEN" and r["outcome"] == "DECLINE")
    c = sum(1 for r in scored if ok(r))
    print("SCORED SUBSET LLM", pct(c, len(scored)), "| always-HOLDS", pct(hold(scored), len(scored)),
          "| always-DECLINE", pct(dec(scored), len(scored)), "| trailing rule", pct(rule(scored), len(scored)))
    g = [r for r in usable if r["outcome"] == "GROWTH"]
    d = [r for r in usable if r["outcome"] == "DECLINE"]
    print("GROWTH recall", pct(sum(1 for r in g if r["verdict"] == "HOLDS"), len(g)),
          "| DECLINE recall", pct(sum(1 for r in d if r["verdict"] == "BROKEN"), len(d)))
    if scored:
        best = max(hold(scored), dec(scored), rule(scored))
        print("RESULT:", "BEATS ALL THREE baselines" if c > best else "NO GAIN over the best baseline", f"(LLM {c} vs best baseline {best} of {len(scored)})")
    print("NOTE: small sample, one run, fundamentals-only, lookahead untested.")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/nse_historical")
    ap.add_argument("--n-cases", type=int, default=100)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--log-path", default="results/week9_backtest_v3_flags_seed7_log.jsonl")
    ap.add_argument("--baselines-only", action="store_true")
    ap.add_argument("--summary-only", action="store_true")
    ap.add_argument("--check-resume", action="store_true", help="verify the log matches the data; writes nothing")
    a = ap.parse_args(argv)
    cases, attempted, skipped = select_cases(a.data_dir, a.n_cases, a.seed, 252, 126)
    print(f"selected {len(cases)} cases (attempted {attempted}, skipped {skipped})")
    if a.baselines_only:
        summarize(cases, "/nonexistent")
        return
    done = check_resume(cases, a.log_path)
    model = os.environ.get("OLLAMA_MODEL", "llama3.2")
    print(f"resume check OK: {done} done, {len(cases) - done} left, model {model}")
    if a.check_resume:
        return
    if not a.summary_only:
        if os.environ.get("LLM_PROVIDER", "ollama").lower() != "ollama":
            raise SystemExit("This run used Ollama; unset LLM_PROVIDER before resuming.")
        meta_path = a.log_path + ".meta.json"
        meta = {}
        if os.path.exists(meta_path):
            with open(meta_path, encoding="utf-8") as f:
                meta = json.load(f)
        meta.update({"attempted": attempted, "skipped": skipped, "selected": len(cases), "seed": a.seed,
                     "label": "exploratory", "temperature": 0.0, "num_predict": 400})
        if done < len(cases):
            meta.setdefault("resumed", []).append({"from_case": done + 1, "model": model})
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=2)
        run_llm(cases, a.log_path)
    summarize(cases, a.log_path)


if __name__ == "__main__":
    main()
