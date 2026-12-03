import json
import os
import sys
from datetime import datetime

import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import backtest_fundamentals_pilot as bt

BACKTEST_LOG = "results/week9_backtest_scaled_log.json"


def render_backtest_panel():
    st.markdown("---")
    st.markdown('<div class="section-kicker">Thesis-Flip Backtest</div>', unsafe_allow_html=True)
    st.caption("Upload a CSV with columns: ticker, cutoff_date (YYYY-MM-DD). "
               "Fundamentals-only backtest on historical NSE data, see ADR 0012.")

    cases_file = st.file_uploader("Backtest cases CSV", type=["csv"], key="bt_cases")
    c1, c2, c3 = st.columns(3)
    data_dir = c1.text_input("NSE data folder", "data/nse_historical")
    lookback = c2.number_input("Lookback days", 60, 756, 252)
    forward = c3.number_input("Forward days", 20, 504, 126)
    bt.OLLAMA_MODEL = st.text_input("Ollama model", bt.OLLAMA_MODEL)

    if cases_file is None or not st.button("Run backtest", type="primary", key="bt_run"):
        return

    cases = pd.read_csv(cases_file)
    cases.columns = [c.strip().lower() for c in cases.columns]
    if not {"ticker", "cutoff_date"} <= set(cases.columns):
        st.error("CSV needs columns: ticker, cutoff_date")
        return

    results, bar, status = [], st.progress(0.0), st.empty()
    os.makedirs(os.path.dirname(BACKTEST_LOG), exist_ok=True)
    for i, row in cases.iterrows():
        ticker, cutoff = str(row["ticker"]).strip(), str(row["cutoff_date"]).strip()
        status.write(f"Running {i + 1}/{len(cases)}: {ticker} @ {cutoff} ...")
        try:
            results.append(bt.run_case(data_dir, ticker, cutoff, int(lookback), int(forward)))
        except Exception as e:
            results.append({"ticker": ticker, "cutoff_date": cutoff, "error": str(e)})
        bar.progress((i + 1) / len(cases))
        with open(BACKTEST_LOG, "w") as f:  # saved after every case
            json.dump({"run_at": datetime.now().isoformat(timespec="seconds"),
                       "lookback_days": int(lookback), "forward_days": int(forward),
                       "results": results}, f, indent=2)
    status.success(f"Done. {len(results)} cases saved to {BACKTEST_LOG}")

    ok = [r for r in results if "error" not in r]
    if not ok:
        st.error("No case completed. Check the data folder and Ollama.")
        return
    df = pd.DataFrame(ok)
    st.dataframe(df[["ticker", "cutoff_date", "llm_verdict", "actual_outcome",
                     "actual_forward_return", "direction_score"]], use_container_width=True)
    scored = df[df["direction_score"].isin(["correct", "incorrect"])]
    majority = df["actual_outcome"].value_counts(normalize=True).max()
    st.write("**Verdict distribution**", df["llm_verdict"].value_counts().to_dict())
    st.write("**Actual outcomes**", df["actual_outcome"].value_counts().to_dict())
    if len(scored):
        st.write(f"**Directional accuracy:** {(scored['direction_score'] == 'correct').mean():.0%} "
                 f"({len(scored)} scored) vs majority-class baseline {majority:.0%}")
    errs = [r for r in results if "error" in r]
    if errs:
        st.warning(f"{len(errs)} case(s) failed, for example: {errs[0]['error']}")

