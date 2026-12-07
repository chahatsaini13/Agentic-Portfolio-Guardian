"""Login / sign-up screen and session start/stop.

Demo-grade authentication (see src/user_store.py). The session keeps the
logged-in username in st.session_state["user"]; the marker DEMO_USER means
"no account, shared sample data"."""

import streamlit as st
import streamlit.components.v1 as components

from src import session_tokens, user_store
from views.common import C, DEFAULT_PORTFOLIO_PATH

# everything that belongs to one person's session and must not leak to the next
_SESSION_KEYS = (
    "final_state", "last_run_ts", "cache_ts_seen", "portfolio_path",
    "theses_edit", "onboarding_done", "fetch_prices", "fetch_market",
)


COOKIE_NAME = "pg_session"
COOKIE_MAX_AGE = session_tokens.DEFAULT_TTL_SECONDS


def render_cookie_command() -> None:
    """Runs the cookie write/delete queued by start_session()/logout().
    Both end in st.rerun(), so the command waits in session_state and runs
    on the next run. The cookie is written by JS, so it cannot be HttpOnly."""
    cmd = st.session_state.pop("_cookie_cmd", None)
    if not cmd:
        return
    action, token = cmd
    if action == "set":
        value = f"{COOKIE_NAME}={token}; path=/; max-age={COOKIE_MAX_AGE}; SameSite=Lax"
    else:
        value = f"{COOKIE_NAME}=; path=/; max-age=0; SameSite=Lax"
    components.html('<script>window.parent.document.cookie = "' + value + '";</script>', height=0)


def restore_session_from_cookie() -> None:
    """After a browser refresh session_state is empty but the browser still
    sends the cookie. A valid, unexpired token logs the same user back in."""
    if st.session_state.get("user"):
        return
    token = st.context.cookies.get(COOKIE_NAME)
    username = session_tokens.validate_token(token) if token else None
    if not username:
        return
    _reset_session()
    st.session_state["user"] = username
    st.session_state["page"] = "Dashboard"
    st.session_state["session_token"] = token
    st.session_state["portfolio_path"] = user_store.user_paths(username)["portfolio"]
    st.session_state["onboarding_done"] = user_store.has_portfolio(username)


def hide_sidebar_css() -> None:
    st.markdown(
        """
        <style>
        section[data-testid="stSidebar"], [data-testid="collapsedControl"],
        [data-testid="stSidebarCollapsedControl"] { display: none !important; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _reset_session() -> None:
    for key in list(st.session_state.keys()):
        if key in _SESSION_KEYS or key.startswith(("thesis_", "ob_", "acct_", "login_", "signup_")):
            del st.session_state[key]


def start_session(username: str) -> None:
    _reset_session()
    st.session_state["user"] = username
    st.session_state["page"] = "Dashboard"
    if username == user_store.DEMO_USER:
        st.session_state["portfolio_path"] = DEFAULT_PORTFOLIO_PATH
        st.session_state["onboarding_done"] = True
    else:
        st.session_state["portfolio_path"] = user_store.user_paths(username)["portfolio"]
        # existing accounts with a portfolio go straight to the dashboard
        st.session_state["onboarding_done"] = user_store.has_portfolio(username)
        token = session_tokens.create_token(username)
        st.session_state["session_token"] = token
        st.session_state["_cookie_cmd"] = ("set", token)
    st.rerun()


def logout() -> None:
    token = st.session_state.get("session_token") or st.context.cookies.get(COOKIE_NAME)
    if token:
        session_tokens.delete_token(token)
    _reset_session()
    st.session_state.pop("user", None)
    st.session_state.pop("session_token", None)
    st.session_state["_cookie_cmd"] = ("clear", None)
    st.session_state["page"] = "Dashboard"
    st.rerun()


def render_auth() -> None:
    hide_sidebar_css()
    _, mid, _ = st.columns([1, 1.3, 1])
    with mid:
        st.markdown(
            f"""
            <div style="text-align:center; margin:3rem 0 1.2rem;">
              <div style="font-size:0.7rem; letter-spacing:0.18em; color:{C['text_muted']};">
                PORTFOLIO GUARDIAN</div>
              <div style="font-size:1.7rem; font-weight:700; color:{C['gold_light']}; margin-top:0.3rem;">
                Sign in to your workspace</div>
              <div style="font-size:0.8rem; color:{C['text_muted']}; margin-top:0.4rem;">
                Informational only. Not investment advice.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        tab_login, tab_signup = st.tabs(["Log in", "Create account"])

        with tab_login:
            with st.form("login_form"):
                username = st.text_input("Username", key="login_username")
                password = st.text_input("Password", type="password", key="login_password")
                submitted = st.form_submit_button("Log in", use_container_width=True)
            if submitted:
                if user_store.verify_user(username, password):
                    start_session(user_store.normalize_username(username))
                else:
                    st.error("Wrong username or password.")

        with tab_signup:
            with st.form("signup_form"):
                new_user = st.text_input("Choose a username", key="signup_username",
                                         help="3-20 characters: letters, digits, underscore")
                new_pw = st.text_input("Choose a password", type="password", key="signup_password",
                                       help=f"At least {user_store.MIN_PASSWORD_LEN} characters")
                new_pw2 = st.text_input("Repeat the password", type="password", key="signup_password2")
                created = st.form_submit_button("Create account", use_container_width=True)
            if created:
                if new_pw != new_pw2:
                    st.error("The two passwords do not match.")
                else:
                    ok, message = user_store.register_user(new_user, new_pw)
                    if ok:
                        start_session(user_store.normalize_username(new_user))
                    else:
                        st.error(message)

        st.markdown(
            f'<div style="text-align:center; margin:1rem 0 0.4rem; font-size:0.75rem; '
            f'color:{C["text_muted"]};">or just look around</div>',
            unsafe_allow_html=True,
        )
        if st.button("Continue as demo user (sample portfolio)", use_container_width=True):
            start_session(user_store.DEMO_USER)
