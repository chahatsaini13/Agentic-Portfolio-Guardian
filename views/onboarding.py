"""First-time setup for a new account: upload the portfolio CSV (step 1),
then say why each holding was bought (step 2). The same upload form is
reused by the account page to replace a portfolio later."""

import streamlit as st

from src import user_store
from views.auth import hide_sidebar_css, logout
from views.common import C

_STATE_KEYS = ("final_state", "last_run_ts", "cache_ts_seen", "theses_edit")


def forget_old_results(username: str) -> None:
    """Called after the portfolio changes: the old analysis is not valid any more."""
    for key in _STATE_KEYS:
        st.session_state.pop(key, None)
    st.session_state["portfolio_path"] = user_store.user_paths(username)["portfolio"]


def portfolio_upload_form(username: str, key: str, button_label: str) -> bool:
    """Upload, validate, preview and save a portfolio CSV. True once saved."""
    st.caption(
        "CSV with the columns ticker, sector, weight. Weights are percentages "
        f"that add up to 100. At most {user_store.MAX_HOLDINGS} holdings."
    )
    st.download_button(
        "Download a CSV template", data=user_store.CSV_TEMPLATE,
        file_name="portfolio_template.csv", mime="text/csv", key=f"{key}_template",
    )
    uploaded = st.file_uploader("Portfolio CSV", type=["csv"], key=f"{key}_csv")
    if uploaded is None:
        return False

    rows, errors = user_store.parse_portfolio(uploaded.getvalue())
    if errors:
        for message in errors[:8]:
            st.error(message)
        return False

    total = sum(r["weight"] for r in rows)
    st.success(f"{len(rows)} holdings found. Weights add up to {total:.1f}%.")
    st.dataframe(rows, use_container_width=True, hide_index=True)
    if st.button(button_label, type="primary", key=f"{key}_save"):
        user_store.save_portfolio(username, rows)
        return True
    return False


def page_onboarding(username: str) -> None:
    hide_sidebar_css()
    _, mid, _ = st.columns([1, 2.2, 1])
    with mid:
        has_portfolio = user_store.has_portfolio(username)
        step = 2 if has_portfolio else 1
        st.markdown(
            f"""
            <div style="margin:2.2rem 0 1rem;">
              <div style="font-size:0.7rem; letter-spacing:0.18em; color:{C['text_muted']};">
                WELCOME, {username.upper()} &middot; STEP {step} OF 2</div>
              <div style="font-size:1.6rem; font-weight:700; color:{C['gold_light']}; margin-top:0.3rem;">
                {"Add your portfolio" if step == 1 else "Why did you buy each holding?"}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if step == 1:
            if portfolio_upload_form(username, "ob_upload", "Save portfolio and continue"):
                forget_old_results(username)
                st.rerun()
            st.markdown(f'<div style="margin:0.8rem 0 0.3rem; font-size:0.8rem; color:{C["text_muted"]};">'
                        "No CSV at hand?</div>", unsafe_allow_html=True)
            if st.button("Use the sample portfolio instead", key="ob_use_sample"):
                user_store.copy_sample(username)
                forget_old_results(username)
                st.rerun()
        else:
            holdings = user_store.read_portfolio(username)
            existing = user_store.load_theses(username)
            st.caption(
                "One sentence per holding is enough, for example: 'I bought this because "
                "digital transformation deals will grow steadily'. The thesis agent checks "
                "whether this reason still holds. You can leave a holding blank and add it "
                "later in Account."
            )
            entered = {}
            for h in holdings:
                entered[h["ticker"]] = st.text_input(
                    f'{h["ticker"]}  ({h["sector"]}, {h["weight"]:g}%)',
                    value=existing.get(h["ticker"], ""),
                    key=f'ob_thesis_{h["ticker"]}',
                )
            if st.button("Save and open the dashboard", type="primary", key="ob_finish"):
                user_store.save_theses(username, entered)
                st.session_state["onboarding_done"] = True
                st.rerun()
            with st.expander("Upload a different CSV instead"):
                if portfolio_upload_form(username, "ob_replace", "Replace portfolio"):
                    forget_old_results(username)
                    st.rerun()

        st.markdown("<div style='height:0.8rem'></div>", unsafe_allow_html=True)
        if st.button("Log out", key="ob_logout"):
            logout()
