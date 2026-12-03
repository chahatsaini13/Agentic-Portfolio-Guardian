import streamlit as st

from src.cache_store import load_verdict_history
from views.common import active_paths, load_portfolio


def _tickers() -> list:
    """Tickers of the active portfolio (the user's own, or the sample one)."""
    try:
        return [h["ticker"] for h in load_portfolio(active_paths()["portfolio"])]
    except Exception:
        return []


def _changes_text(key_changes) -> str:
    if isinstance(key_changes, (list, tuple)):
        return "; ".join(str(c) for c in key_changes) or "-"
    return str(key_changes) if key_changes else "-"


def page_history():
    st.markdown('<div class="section-kicker">Analysis History</div>', unsafe_allow_html=True)

    tickers = _tickers()
    if not tickers:
        st.info("No portfolio loaded yet.")
        return

    ticker = st.selectbox("Ticker", tickers)
    rows = load_verdict_history(ticker, active_paths()["history_dir"])
    if not rows:
        st.info("No history yet. Run a full analysis to record the first entry.")
        return

    table = [
        {
            "Time": r.get("timestamp"),
            "Verdict": r.get("verdict") or "-",
            "Key changes": _changes_text(r.get("key_changes")),
        }
        for r in reversed(rows)  # newest first
    ]
    st.dataframe(table, use_container_width=True, hide_index=True)
