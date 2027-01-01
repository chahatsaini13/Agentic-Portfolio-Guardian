"""Resume behaviour of scripts/backtest_v3_flags.py, on synthetic prices with a fake LLM."""
import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import backtest_v3_flags as v3

REPLY = '{"thesis_status": "HOLDS", "reasoning": "x"}'


@pytest.fixture
def run(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    dates = pd.bdate_range("2010-01-01", periods=600)
    for i in range(6):
        prices = 100 + np.cumsum(np.random.default_rng(i).normal(0, 1, 600)) * 0.3
        pd.DataFrame({"Date": dates, "Close": prices}).to_csv(data / f"T{i}.csv", index=False)
    log = tmp_path / "log.jsonl"
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    calls = []

    def go(*extra, fail_after=None):
        def fake(prompt, **kwargs):
            if fail_after is not None and len(calls) >= fail_after:
                raise ConnectionError("ollama down")
            calls.append(prompt)
            return REPLY
        monkeypatch.setattr(v3, "call_llm", fake)
        v3.main(["--data-dir", str(data), "--n-cases", "6", "--log-path", str(log), *extra])

    go.log, go.calls, go.data = log, calls, data
    return go


def test_resume_keeps_finished_rows_and_retries_failures(run):
    with pytest.raises(SystemExit):
        run(fail_after=3)
    first = run.log.read_bytes()
    assert len(first.splitlines()) == 3
    run()
    assert run.log.read_bytes().startswith(first)
    assert len(run.log.read_bytes().splitlines()) == 6
    assert len(run.calls) == 6


def test_check_resume_writes_nothing(run):
    run("--check-resume")
    assert not run.log.exists()
    assert not os.path.exists(str(run.log) + ".meta.json")


def test_changed_data_is_refused(run):
    with pytest.raises(SystemExit):
        run(fail_after=3)
    row = json.loads(run.log.read_text().splitlines()[0])
    path = run.data / f"{row['ticker']}.csv"
    df = pd.read_csv(path)
    df["Close"] = df["Close"] + 5
    df.to_csv(path, index=False)
    before = run.log.read_bytes()
    with pytest.raises(SystemExit, match="RESUME CHECK FAILED"):
        run()
    assert run.log.read_bytes() == before
