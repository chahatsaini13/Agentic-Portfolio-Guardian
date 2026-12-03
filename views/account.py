"""Settings page for a logged-in user: their portfolio, their theses and
the analysis options. (The demo session keeps the original Settings page.)"""

import streamlit as st

from src import user_store
from views.auth import logout
from views.common import C, run_analysis
from views.onboarding import forget_old_results, portfolio_upload_form


def page_account(username: str) -> None:
    st.markdown('<div class="section-kicker">Account</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div style="font-size:0.85rem; color:{C["text_muted"]}; margin-bottom:0.8rem;">'
        f"Signed in as <b>{username}</b></div>",
        unsafe_allow_html=True,
    )

    holdings = user_store.read_portfolio(username)

    st.markdown("**Portfolio**")
    if holdings:
        st.dataframe(holdings, use_container_width=True, hide_index=True)
    else:
        st.info("No portfolio saved yet.")
    with st.expander("Replace the portfolio with a new CSV"):
        st.caption("Replacing the portfolio clears the current analysis. Verdict history is kept.")
        if portfolio_upload_form(username, "acct_replace", "Replace portfolio"):
            forget_old_results(username)
            st.session_state["onboarding_done"] = False  # ask for the new holdings' theses
            st.rerun()

    st.markdown("---")
    st.markdown("**Investment theses**")
    st.caption("Why you hold each stock. The thesis agent checks whether this reason still holds.")
    existing = user_store.load_theses(username)
    entered = {
        h["ticker"]: st.text_input(
            h["ticker"], value=existing.get(h["ticker"], ""), key=f'acct_thesis_{h["ticker"]}'
        )
        for h in holdings
    }
    if st.button("Save theses", key="acct_save_theses"):
        user_store.save_theses(username, entered)
        st.success("Theses saved. They are used by the next analysis.")

    st.markdown("---")
    st.markdown("**Analysis options**")
    st.session_state["fetch_prices"] = st.checkbox(
        "Fetch live prices", value=st.session_state.get("fetch_prices", True), key="acct_fetch_prices"
    )
    st.session_state["fetch_market"] = st.checkbox(
        "Fetch market data", value=st.session_state.get("fetch_market", True), key="acct_fetch_market"
    )
    if st.button("Run Full Analysis", type="primary", key="acct_run", disabled=not holdings):
        run_analysis()
        st.rerun()

    st.markdown("---")
    if st.button("Log out", key="acct_logout"):
        logout()
