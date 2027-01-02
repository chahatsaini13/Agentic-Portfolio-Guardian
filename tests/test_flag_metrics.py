import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from flag_metrics import report


def row(outcome, verdict, trailing=0.1):
    return {"outcome": outcome, "verdict": verdict, "trailing_return": trailing}


def test_primary_metric():
    n, out = report([row("DECLINE", "WEAKENING"), row("DECLINE", "HOLDS"), row("GROWTH", "HOLDS"),
                     row("GROWTH", None), row("FLAT", "BROKEN")])
    assert n == 4
    m = out["model"]
    assert m["decline_recall"] == 0.5 and m["balanced_accuracy"] == 0.5
    assert abs(m["macro_f1"] - (0.5 * (2 / 3) + 0.5 * 0.5)) < 1e-9
    assert out["always_HOLDS"]["balanced_accuracy"] == 0.5
