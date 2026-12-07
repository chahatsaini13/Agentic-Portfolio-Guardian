import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import pytest

from src import session_tokens


@pytest.fixture(autouse=True)
def users_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("GUARDIAN_USERS_DIR", str(tmp_path))
    return tmp_path


def test_create_then_validate():
    token = session_tokens.create_token("alice", now=1000)
    assert session_tokens.validate_token(token, now=1001) == "alice"


def test_unknown_and_empty_token_rejected():
    assert session_tokens.validate_token("nope") is None
    assert session_tokens.validate_token("") is None
    assert session_tokens.validate_token(None) is None


def test_expired_token_rejected_and_removed(users_dir):
    token = session_tokens.create_token("alice", ttl_seconds=60, now=1000)
    assert session_tokens.validate_token(token, now=1059) == "alice"
    assert session_tokens.validate_token(token, now=1061) is None
    assert json.loads((users_dir / "sessions.json").read_text()) == {}


def test_logout_deletes_token():
    token = session_tokens.create_token("alice", now=1000)
    assert session_tokens.delete_token(token) is True
    assert session_tokens.validate_token(token, now=1001) is None
    assert session_tokens.delete_token(token) is False


def test_only_hash_is_stored(users_dir):
    token = session_tokens.create_token("alice", now=1000)
    raw = (users_dir / "sessions.json").read_text()
    assert token not in raw
    assert "alice" in raw


def test_tokens_are_unique_and_independent():
    a = session_tokens.create_token("alice", now=1000)
    b = session_tokens.create_token("bob", now=1000)
    assert a != b
    session_tokens.delete_token(a)
    assert session_tokens.validate_token(b, now=1001) == "bob"

def test_non_string_token_is_rejected_without_crashing():
    assert session_tokens.validate_token(b"bytes") is None
    assert session_tokens.validate_token(12345) is None
    assert session_tokens.delete_token(object()) is False
