"""DB-mode tests for user_store / session_tokens / cache_store on temp SQLite."""

import os
import shutil

import pytest

from src import cache_store, session_tokens, storage, user_store

PASSWORD = "correct-horse-1"
ROWS = [
    {"ticker": "TCS.NS", "sector": "IT", "weight": 60.0},
    {"ticker": "ITC.NS", "sector": "FMCG", "weight": 40.0},
]
FINAL_STATE = {
    "holdings": [{"ticker": "TCS.NS"}],
    "final_output": {"per_holding": [{"ticker": "TCS.NS", "thesis_status": "HOLDS"}]},
    "per_holding_results": {"TCS.NS": {"thesis_agent": {"key_changes": ["margin up"]}}},
    "errors": [],
}


@pytest.fixture(autouse=True)
def db_mode(tmp_path, monkeypatch):
    monkeypatch.setenv("GUARDIAN_USERS_DIR", str(tmp_path / "users"))
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + (tmp_path / "app.db").as_posix())
    monkeypatch.setattr(user_store, "PBKDF2_ITERATIONS", 1000)
    storage.reset_caches()
    yield
    storage.reset_caches()


def restart():
    """What a Render restart does: local disk gone, process memory gone."""
    shutil.rmtree(user_store.users_dir(), ignore_errors=True)
    storage.reset_caches()


def test_everything_survives_a_restart():
    assert user_store.register_user("Alice", PASSWORD)[0]
    user_store.save_portfolio("alice", ROWS)
    user_store.save_theses("alice", {"TCS.NS": "steady compounder"})
    paths = user_store.user_paths("alice")
    cache_store.save_latest_state(FINAL_STATE, paths["state"])
    cache_store.append_verdict_history(FINAL_STATE, paths["history_dir"])
    token = session_tokens.create_token("alice")
    assert not os.path.exists(os.path.join(user_store.users_dir(), "users.json"))
    assert not os.path.exists(os.path.join(user_store.users_dir(), "sessions.json"))

    restart()

    assert user_store.verify_user("alice", PASSWORD)
    assert not user_store.verify_user("alice", "wrong-password")
    assert user_store.has_portfolio("alice")
    assert user_store.read_portfolio("alice") == ROWS
    assert user_store.load_theses("alice") == {"TCS.NS": "steady compounder"}
    state = cache_store.load_latest_state(paths["state"])
    assert state["final_output"] == FINAL_STATE["final_output"]
    history = cache_store.load_verdict_history("TCS.NS", paths["history_dir"])
    assert [(h["verdict"], h["key_changes"]) for h in history] == [("HOLDS", ["margin up"])]
    assert session_tokens.validate_token(token) == "alice"


def test_duplicate_username_is_rejected():
    assert user_store.register_user("alice", PASSWORD)[0]
    assert user_store.register_user("ALICE", PASSWORD) == (False, "That username is already taken.")


def test_new_portfolio_clears_state_and_dropped_theses_keeps_history():
    user_store.register_user("alice", PASSWORD)
    user_store.save_portfolio("alice", ROWS)
    user_store.save_theses("alice", {"TCS.NS": "a", "ITC.NS": "b"})
    paths = user_store.user_paths("alice")
    cache_store.save_latest_state(FINAL_STATE, paths["state"])
    cache_store.append_verdict_history(FINAL_STATE, paths["history_dir"])

    user_store.save_portfolio("alice", [{"ticker": "ITC.NS", "sector": "FMCG", "weight": 100.0}])
    restart()

    assert cache_store.load_latest_state(paths["state"]) is None
    assert user_store.load_theses("alice") == {"ITC.NS": "b"}
    assert len(cache_store.load_verdict_history("TCS.NS", paths["history_dir"])) == 1


def test_sample_portfolio_survives_a_restart(tmp_path, monkeypatch):
    portfolio = tmp_path / "sample.csv"
    portfolio.write_text("ticker,sector,weight\nTCS.NS,IT,100\n", encoding="utf-8")
    theses = tmp_path / "sample_theses.json"
    theses.write_text('{"TCS.NS": "sample thesis"}', encoding="utf-8")
    monkeypatch.setattr(user_store, "SAMPLE_PORTFOLIO_PATH", str(portfolio))
    monkeypatch.setattr(user_store, "SAMPLE_THESES_PATH", str(theses))
    user_store.register_user("alice", PASSWORD)
    user_store.copy_sample("alice")

    restart()

    assert [r["ticker"] for r in user_store.read_portfolio("alice")] == ["TCS.NS"]
    assert user_store.load_theses("alice") == {"TCS.NS": "sample thesis"}


def test_token_expiry_delete_and_bad_input():
    expired = session_tokens.create_token("alice", ttl_seconds=10, now=1000.0)
    assert session_tokens.validate_token(expired, now=1005.0) == "alice"
    assert session_tokens.validate_token(expired, now=1010.0) is None
    assert session_tokens.validate_token(expired, now=1005.0) is None
    live = session_tokens.create_token("alice")
    assert session_tokens.delete_token(live)
    assert not session_tokens.delete_token(live)
    assert session_tokens.validate_token(live) is None
    assert session_tokens.validate_token(123) is None


def test_shared_demo_paths_stay_on_files(tmp_path):
    state = str(tmp_path / "results" / "latest_state.json")
    history = str(tmp_path / "results" / "verdict_history")
    cache_store.save_latest_state(FINAL_STATE, state)
    cache_store.append_verdict_history(FINAL_STATE, history)
    assert os.path.exists(state)
    assert os.path.exists(os.path.join(history, "TCS.NS.json"))
