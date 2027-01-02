"""Primary backtest metric of docs/evaluation_protocol.md, computed from a v2/v3 JSONL log.

    python scripts/flag_metrics.py results/week9_backtest_v3_flags_seed7_log.jsonl

Positive class = DECLINE. WEAKENING or BROKEN predicts DECLINE, HOLDS predicts GROWTH.
Any other verdict counts as wrong. FLAT outcomes are left out.
"""
import json
import sys

LABELS = ("DECLINE", "GROWTH")
PREDICT = {"WEAKENING": "DECLINE", "BROKEN": "DECLINE", "HOLDS": "GROWTH"}


def metrics(pairs):
    """pairs: (actual, predicted). predicted may be None (no usable verdict)."""
    recall, f1 = {}, {}
    for c in LABELS:
        tp = sum(1 for a, p in pairs if a == c and p == c)
        actual = sum(1 for a, _ in pairs if a == c)
        predicted = sum(1 for _, p in pairs if p == c)
        recall[c] = tp / actual if actual else float("nan")
        f1[c] = 2 * tp / (actual + predicted) if actual + predicted else 0.0
    return {"balanced_accuracy": sum(recall.values()) / 2, "macro_f1": sum(f1.values()) / 2,
            "decline_recall": recall["DECLINE"]}


def report(rows):
    rows = [r for r in rows if r["outcome"] in LABELS]
    systems = {
        "model": [PREDICT.get(r["verdict"]) for r in rows],
        "always_HOLDS": ["GROWTH"] * len(rows),
        "always_flag": ["DECLINE"] * len(rows),
        "trailing_sign": ["GROWTH" if r["trailing_return"] > 0 else "DECLINE" for r in rows],
    }
    actual = [r["outcome"] for r in rows]
    return len(rows), {name: metrics(list(zip(actual, p))) for name, p in systems.items()}


if __name__ == "__main__":
    with open(sys.argv[1], encoding="utf-8") as f:
        n, out = report([json.loads(line) for line in f if line.strip()])
    print(f"EXPLORATORY unless this is the frozen test run. usable cases: {n}")
    for name, m in out.items():
        print(f"{name:14s} " + "  ".join(f"{k}={v:.3f}" for k, v in m.items()))
