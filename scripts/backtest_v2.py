"""
Backtest v2: random-case, multi-run, baseline-aware version of the
fundamentals-only thesis backtest. Reuses scoring/feature functions from
backtest_fundamentals_pilot.py unchanged. Does NOT touch old logs.

Honest limits: fundamentals-only (no news); cases are random tickers/dates
(not extreme-return picks) but still a small sample; lookahead contamination
(ticker + date appear in the prompt) is NOT tested.

Usage:
  python scripts/backtest_v2.py --n-cases 5 --log-path /tmp/v2_test.jsonl
  python scripts/backtest_v2.py                      # full run (60 cases x 3 runs)
  python scripts/backtest_v2.py --summary-only
"""
import argparse, glob, json, os, random, re, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from backtest_fundamentals_pilot import (
    load_price_series, compute_features_at_cutoff, classify_actual_outcome,
    build_backtest_prompt, parse_verdict,
)
from src.llm_client import call_llm

VALID = ("HOLDS", "WEAKENING", "BROKEN", "INSUFFICIENT_DATA")
RUN_TEMPS = [0.0, 0.7, 0.7]   # run 1 = primary (comparable to old runs)
LOG_DEFAULT = "results/week9_backtest_v2_log.jsonl"
META_DEFAULT = "results/week9_backtest_v2_meta.json"


def select_cases(data_dir, n, seed, lookback, forward):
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


def run_llm(cases, log_path):
    done = set()
    if os.path.exists(log_path):
        for line in open(log_path):
            if line.strip():
                r = json.loads(line)
                done.add((r["ticker"], r["cutoff"]))
    os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
    with open(log_path, "a") as f:
        for k, c in enumerate(cases, 1):
            if (c["ticker"], c["cutoff"]) in done:
                continue
            print(f"[{k}/{len(cases)}] {c['ticker']} @ {c['cutoff']}", flush=True)
            prompt = build_backtest_prompt(c["ticker"], c["features"])
            runs = []
            for j, temp in enumerate(RUN_TEMPS, 1):
                try:
                    raw = call_llm(prompt, json_mode=True, temperature=temp, num_predict=400)
                    err = None
                except Exception as e:
                    raw, err = "", str(e)
                pv = parse_verdict(raw) if raw else {"thesis_status": "PARSE_ERROR", "reasoning": ""}
                runs.append({"run": j, "temperature": temp, "raw": raw, "error": err,
                             "strict": pv["thesis_status"], "recovered": recover(raw)})
            row = {"ticker": c["ticker"], "cutoff": c["cutoff"],
                   "trailing_return": c["features"]["trailing_cumulative_return"],
                   "fwd_return": c["fwd_return"], "outcome": c["outcome"], "runs": runs}
            f.write(json.dumps(row) + "\n")
            f.flush()


def summarize(log_path, meta_path):
    rows = [json.loads(l) for l in open(log_path) if l.strip()]
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    usable = [r for r in rows if r["outcome"] in ("GROWTH", "DECLINE")]
    all_runs = [x for r in rows for x in r["runs"]]
    prim = lambda r: r["runs"][0]["recovered"]

    print("\n" + "=" * 60 + "\nBACKTEST V2 SUMMARY\n" + "=" * 60)
    print(f"cases attempted (tickers drawn): {meta.get('attempted', 'n/a')}")
    print(f"cases skipped: {sum(meta.get('skipped', {}).values()) if meta else 'n/a'}  {meta.get('skipped', '')}")
    print(f"cases with outcome (LLM run): {len(rows)}  "
          f"(GROWTH/DECLINE usable: {len(usable)}, FLAT: {len(rows) - len(usable)})")
    sp = sum(1 for x in all_runs if x["strict"] in VALID)
    print(f"strict parsed: {sp}/{len(all_runs)} runs; primary run: "
          f"{sum(1 for r in rows if r['runs'][0]['strict'] in VALID)}/{len(rows)}")
    print("recovered verdict counts (primary run, all cases):",
          dict(Counter(prim(r) or "NO_VERDICT" for r in rows)))

    scored = [r for r in usable if prim(r) in ("HOLDS", "BROKEN")]
    ok = lambda r: (prim(r) == "HOLDS" and r["outcome"] == "GROWTH") or \
                   (prim(r) == "BROKEN" and r["outcome"] == "DECLINE")
    correct = sum(1 for r in scored if ok(r))
    print(f"scored (HOLDS/BROKEN on GROWTH/DECLINE cases): {len(scored)}, correct: {correct}")
    if scored:
        print(f"LLM accuracy on scored: {correct / len(scored):.3f}")
    if usable:
        dec = sum(1 for r in usable if r["outcome"] == "DECLINE")
        rule = sum(1 for r in usable if (r["trailing_return"] > 0) == (r["outcome"] == "GROWTH"))
        print(f"always-DECLINE baseline (all {len(usable)} usable): {dec / len(usable):.3f}")
        print(f"rule baseline (GROWTH if trailing>0) (all {len(usable)} usable): {rule / len(usable):.3f}")
    if scored:
        d2 = sum(1 for r in scored if r["outcome"] == "DECLINE")
        r2 = sum(1 for r in scored if (r["trailing_return"] > 0) == (r["outcome"] == "GROWTH"))
        print(f"  same scored subset -> always-DECLINE: {d2 / len(scored):.3f}, rule: {r2 / len(scored):.3f}")
    g = [r for r in usable if r["outcome"] == "GROWTH"]
    d = [r for r in usable if r["outcome"] == "DECLINE"]
    print(f"GROWTH recall (HOLDS): {sum(1 for r in g if prim(r) == 'HOLDS')}/{len(g)}")
    print(f"DECLINE recall (BROKEN): {sum(1 for r in d if prim(r) == 'BROKEN')}/{len(d)}")
    full = [r for r in rows if all(x["recovered"] for x in r["runs"])]
    if full:
        same = sum(1 for r in full if len({x["recovered"] for x in r["runs"]}) == 1)
        match = sum(1 for r in full for x in r["runs"][1:] if x["recovered"] == r["runs"][0]["recovered"])
        print(f"consistency: all 3 runs same verdict in {same}/{len(full)} cases; "
              f"run2/run3 match run1 in {match}/{2 * len(full)} comparisons")
    print("NOTE: random cases, small sample; fundamentals-only; lookahead contamination untested; "
          "run 2-3 use temperature 0.7 (stability check, not the primary verdict).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default="data/nse_historical")
    ap.add_argument("--n-cases", type=int, default=60)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--lookback-days", type=int, default=252)
    ap.add_argument("--forward-days", type=int, default=126)
    ap.add_argument("--log-path", default=LOG_DEFAULT)
    ap.add_argument("--meta-path", default=None)
    ap.add_argument("--summary-only", action="store_true")
    a = ap.parse_args()
    meta_path = a.meta_path or (META_DEFAULT if a.log_path == LOG_DEFAULT else a.log_path + ".meta.json")
    if not a.summary_only:
        cases, attempted, skipped = select_cases(a.data_dir, a.n_cases, a.seed, a.lookback_days, a.forward_days)
        os.makedirs(os.path.dirname(meta_path) or ".", exist_ok=True)
        json.dump({"attempted": attempted, "skipped": skipped, "selected": len(cases), "seed": a.seed},
                  open(meta_path, "w"), indent=2)
        print(f"selected {len(cases)} cases (attempted {attempted}, skipped {skipped})")
        run_llm(cases, a.log_path)
    summarize(a.log_path, meta_path)


main()
