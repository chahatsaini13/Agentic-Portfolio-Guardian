"""Server-side session tokens for staying logged in across a browser refresh.

The browser holds a random token in a cookie. Only the SHA-256 hash of the
token is stored here (users/sessions.json) with the username and an expiry,
so a leaked file does not reveal usable tokens. No Streamlit imports.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import threading
import time

from src import storage, user_store

DEFAULT_TTL_SECONDS = 7 * 24 * 3600
_lock = threading.Lock()


def _path() -> str:
    return os.path.join(user_store.users_dir(), "sessions.json")


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _load() -> dict:
    if not os.path.exists(_path()):
        return {}
    try:
        with open(_path(), encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def _save(data: dict) -> None:
    user_store._atomic_write(_path(), json.dumps(data, indent=2))


def create_token(username: str, ttl_seconds: int = DEFAULT_TTL_SECONDS, now: float | None = None) -> str:
    now = time.time() if now is None else now
    token = secrets.token_urlsafe(32)
    if storage.enabled():
        storage.put_session(_hash(token), username, now + ttl_seconds, now)
        return token
    with _lock:
        data = _load()
        data = {h: r for h, r in data.items() if r.get("expires", 0) > now}
        data[_hash(token)] = {"username": username, "expires": now + ttl_seconds}
        _save(data)
    return token


def validate_token(token: str, now: float | None = None) -> str | None:
    if not token or not isinstance(token, str):
        return None
    now = time.time() if now is None else now
    if storage.enabled():
        found = storage.get_session(_hash(token))
        if found is None:
            return None
        username, expires = found
        if expires <= now:
            storage.delete_session(_hash(token))
            return None
        return username
    with _lock:
        data = _load()
        rec = data.get(_hash(token))
        if rec is None:
            return None
        if rec.get("expires", 0) <= now:
            del data[_hash(token)]
            _save(data)
            return None
        return rec["username"]


def delete_token(token: str) -> bool:
    if not token or not isinstance(token, str):
        return False
    if storage.enabled():
        return storage.delete_session(_hash(token))
    with _lock:
        data = _load()
        if _hash(token) not in data:
            return False
        del data[_hash(token)]
        _save(data)
        return True
