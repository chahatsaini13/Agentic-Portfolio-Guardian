"""Tests for src/storage.py on a temporary SQLite file (no network, no Postgres)."""

import os

import pytest

from src import storage


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///" + str(tmp_path / "test.db"))
    monkeypatch.setenv("GUARDIAN_USERS_DIR", str(tmp_path / "users"))
    storage.reset_caches()
    yield tmp_path
    storage.reset_caches()


RECORD = {"salt": "ab" * 16, "iterations": 600000, "hash": "cd" * 32, "created": "2026-12-08T10:00:00+00:00"}


def test_disabled_when_url_unset():
    assert storage.enabled() is False


def test_unsupported_scheme_raises_without_leaking_url(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "mysql://user:s3cret@host/db")
    with pytest.raises(storage.StorageError) as exc:
        storage.enabled()
    assert "s3cret" not in str(exc.value)
    assert "mysql://" not in str(exc.value)


def test_schema_is_idempotent(db):
    storage.init_schema()
    storage.reset_caches()
    storage.init_schema()  # second run on an existing database must not fail
    assert storage.enabled() is True


def test_user_create_get_and_duplicate(db):
    assert storage.get_user("alice") is None
    assert storage.create_user("alice", RECORD) is True
    assert storage.create_user("alice", {**RECORD, "hash": "ff" * 32}) is False
    got = storage.get_user("alice")
    assert got == RECORD  # first record kept, duplicate did not overwrite


def test_session_roundtrip_delete_and_prune(db):
    storage.put_session("h1", "alice", expires=2000.0, now=1000.0)
    assert storage.get_session("h1") == ("alice", 2000.0)
    storage.put_session("h2", "bob", expires=3000.0, now=2500.0)  # prunes h1 (expired at 2000)
    assert storage.get_session("h1") is None
    assert storage.get_session("h2") == ("bob", 3000.0)
    assert storage.delete_session("h2") is True
    assert storage.delete_session("h2") is False


def test_portfolio_theses_state_roundtrip_and_overwrite(db):
    assert storage.get_portfolio("alice") is None
    assert storage.get_theses("alice") is None
    assert storage.get_state("alice") is None
    storage.put_portfolio("alice", "ticker,sector,weight\nTCS.NS,IT,100\n")
    storage.put_portfolio("alice", "ticker,sector,weight\nITC.NS,FMCG,100\n")
    assert "ITC.NS" in storage.get_portfolio("alice")
    assert "TCS.NS" not in storage.get_portfolio("alice")
    storage.put_theses("alice", {"ITC.NS": "steady cash flows"})
    assert storage.get_theses("alice") == {"ITC.NS": "steady cash flows"}
    storage.put_state("alice", {"final_output": {"x": 1}, "last_updated": "t"})
    assert storage.get_state("alice")["final_output"] == {"x": 1}
    storage.delete_state("alice")
    assert storage.get_state("alice") is None


def test_users_do_not_see_each_others_data(db):
    storage.put_portfolio("alice", "a")
    storage.put_theses("alice", {"T": "x"})
    assert storage.get_portfolio("bob") is None
    assert storage.get_theses("bob") is None


def test_verdicts_append_order_and_isolation(db):
    e1 = {"ticker": "TCS.NS", "timestamp": "t1", "verdict": "HOLDS", "key_changes": ["a"]}
    e2 = {"ticker": "TCS.NS", "timestamp": "t2", "verdict": "WEAKENING", "key_changes": []}
    other = {"ticker": "ITC.NS", "timestamp": "t1", "verdict": None, "key_changes": ["z"]}
    storage.append_verdicts("alice", [e1, other])
    storage.append_verdicts("alice", [e2])
    storage.append_verdicts("bob", [{**e1, "verdict": "BROKEN"}])
    assert storage.list_verdicts("alice", "TCS.NS") == [
        {"timestamp": "t1", "verdict": "HOLDS", "key_changes": ["a"]},
        {"timestamp": "t2", "verdict": "WEAKENING", "key_changes": []},
    ]
    assert storage.list_verdicts("alice", "ITC.NS")[0]["verdict"] is None
    assert storage.list_verdicts("bob", "TCS.NS")[0]["verdict"] == "BROKEN"
    assert storage.list_verdicts("alice", "NOPE.NS") == []


def test_append_verdicts_empty_is_noop(db):
    storage.append_verdicts("alice", [])
    assert storage.list_verdicts("alice", "TCS.NS") == []


def test_user_from_path_routing(db):
    users = str(db / "users")
    assert storage.user_from_path(os.path.join(users, "alice", "latest_state.json")) == "alice"
    assert storage.user_from_path(os.path.join(users, "alice", "verdict_history")) == "alice"
    assert storage.user_from_path(os.path.join(users, "users.json")) is None
    assert storage.user_from_path(os.path.join(users, "sessions.json")) is None
    assert storage.user_from_path("results/latest_state.json") is None
    assert storage.user_from_path("data/sample_portfolio.csv") is None
    assert storage.user_from_path(os.path.join(users, "..", "evil", "x.json")) is None
    assert storage.user_from_path("") is None


def _paths(base):
    return {
        "dir": str(base),
        "portfolio": str(base / "portfolio.csv"),
        "theses": str(base / "theses.json"),
    }


def test_restore_writes_missing_files_only_once(db):
    storage.put_portfolio("alice", "ticker,sector,weight\nTCS.NS,IT,100\n")
    storage.put_theses("alice", {"TCS.NS": "digital demand"})
    paths = _paths(db / "users" / "alice")
    assert storage.restore_user_files("alice", paths) == ["portfolio", "theses"]
    with open(paths["portfolio"], encoding="utf-8") as f:
        assert "TCS.NS" in f.read()
    # second call in the same process does nothing
    os.remove(paths["portfolio"])
    assert storage.restore_user_files("alice", paths) == []


def test_restore_never_overwrites_existing_file(db):
    storage.put_portfolio("alice", "from-database")
    base = db / "users" / "alice"
    base.mkdir(parents=True)
    (base / "portfolio.csv").write_text("local-copy", encoding="utf-8")
    assert storage.restore_user_files("alice", _paths(base)) == []
    assert (base / "portfolio.csv").read_text(encoding="utf-8") == "local-copy"


def test_restore_with_nothing_stored_creates_nothing(db):
    paths = _paths(db / "users" / "newuser")
    assert storage.restore_user_files("newuser", paths) == []
    assert not os.path.exists(paths["portfolio"])


def test_restore_is_noop_in_file_mode(tmp_path, monkeypatch):
    # DATABASE_URL is cleared by conftest.py
    assert storage.restore_user_files("alice", _paths(tmp_path / "alice")) == []
