"""Optional database backend for accounts, sessions and per-user data.

Why: on hosts with an ephemeral disk (Render free tier) everything written
under users/ is lost on restart. When DATABASE_URL is set, the modules
user_store, session_tokens and cache_store keep that data here instead.

DATABASE_URL
    unset / empty            file mode: this module is not used at all
    postgresql://... or
    postgres://...           PostgreSQL through psycopg (imported lazily)
    sqlite:///<path>         SQLite file (tests, optional local use)
    anything else            StorageError. It never falls back to files
                             silently, because that would bring back the
                             "accounts vanish" problem without any warning.

Tables are prefixed pg_ so they can never collide with src/db.py's tables.
No Streamlit imports. The URL is a secret: it is never put in a message.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import threading
from contextlib import contextmanager

_USERNAME_RE = re.compile(r"^[a-z0-9_]{3,20}$")

_lock = threading.Lock()
_initialised: set = set()
_restored: set = set()


class StorageError(RuntimeError):
    """The database is configured but cannot be used."""


# --------------------------------------------------------------------------
# configuration and connections
# --------------------------------------------------------------------------

def _url() -> str:
    return (os.environ.get("DATABASE_URL") or "").strip()


def _kind() -> str | None:
    url = _url()
    if not url:
        return None
    if url.startswith(("postgresql://", "postgres://")):
        return "postgres"
    if url.startswith("sqlite:///"):
        return "sqlite"
    raise StorageError(
        "DATABASE_URL has an unsupported scheme. Use postgresql://... "
        "or sqlite:///path (the value is not shown because it is a secret)."
    )


def enabled() -> bool:
    """True when DATABASE_URL is set. Raises StorageError if it is invalid."""
    return _kind() is not None


def reset_caches() -> None:
    """Forget which schemas / users were already handled (used by tests)."""
    with _lock:
        _initialised.clear()
        _restored.clear()


def _q(sql: str) -> str:
    """The SQL below is written with ? placeholders; PostgreSQL wants %s."""
    return sql.replace("?", "%s") if _kind() == "postgres" else sql


@contextmanager
def _conn():
    kind = _kind()
    if kind is None:
        raise StorageError("DATABASE_URL is not set.")
    if kind == "sqlite":
        import sqlite3

        path = _url()[len("sqlite:///"):]
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        con = sqlite3.connect(path, timeout=30)
    else:
        try:
            import psycopg
        except ImportError as exc:
            raise StorageError(
                "psycopg is not installed; add psycopg[binary] to requirements.txt."
            ) from exc
        try:
            # prepare_threshold=None: no server-side prepared statements, so
            # a pooled connection string cannot break them.
            con = psycopg.connect(_url(), prepare_threshold=None, connect_timeout=15)
        except Exception as exc:
            raise StorageError(
                f"Could not connect to the database ({type(exc).__name__})."
            ) from exc
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def _run(con, sql: str, params: tuple = ()):
    cur = con.cursor()
    cur.execute(_q(sql), params)
    return cur


# --------------------------------------------------------------------------
# schema
# --------------------------------------------------------------------------

def _schema_statements(kind: str) -> list:
    pk = "BIGSERIAL PRIMARY KEY" if kind == "postgres" else "INTEGER PRIMARY KEY AUTOINCREMENT"
    return [
        "CREATE TABLE IF NOT EXISTS pg_users ("
        "username TEXT PRIMARY KEY, salt TEXT NOT NULL, iterations INTEGER NOT NULL, "
        "hash TEXT NOT NULL, created TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS pg_sessions ("
        "token_hash TEXT PRIMARY KEY, username TEXT NOT NULL, expires DOUBLE PRECISION NOT NULL)",
        "CREATE INDEX IF NOT EXISTS idx_pg_sessions_expires ON pg_sessions (expires)",
        "CREATE TABLE IF NOT EXISTS pg_portfolios ("
        "username TEXT PRIMARY KEY, csv_text TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS pg_theses ("
        "username TEXT PRIMARY KEY, json_text TEXT NOT NULL)",
        "CREATE TABLE IF NOT EXISTS pg_state ("
        "username TEXT PRIMARY KEY, json_text TEXT NOT NULL)",
        f"CREATE TABLE IF NOT EXISTS pg_verdicts (id {pk}, username TEXT NOT NULL, "
        "ticker TEXT NOT NULL, ts TEXT NOT NULL, verdict TEXT, key_changes TEXT NOT NULL)",
        "CREATE INDEX IF NOT EXISTS idx_pg_verdicts_lookup ON pg_verdicts (username, ticker, id)",
    ]


def init_schema() -> None:
    """Create the tables if needed. Idempotent; runs once per process."""
    kind = _kind()
    if kind is None:
        return
    key = _url()
    with _lock:
        if key in _initialised:
            return
        with _conn() as con:
            for stmt in _schema_statements(kind):
                _run(con, stmt)
        _initialised.add(key)


# --------------------------------------------------------------------------
# accounts
# --------------------------------------------------------------------------

def get_user(username: str) -> dict | None:
    init_schema()
    with _conn() as con:
        row = _run(
            con, "SELECT salt, iterations, hash, created FROM pg_users WHERE username = ?",
            (username,),
        ).fetchone()
    if row is None:
        return None
    return {"salt": row[0], "iterations": int(row[1]), "hash": row[2], "created": row[3]}


def create_user(username: str, record: dict) -> bool:
    """Insert a new account. Returns False if the username already exists
    (the primary key decides, so two simultaneous sign-ups cannot both win)."""
    init_schema()
    with _conn() as con:
        cur = _run(
            con,
            "INSERT INTO pg_users (username, salt, iterations, hash, created) "
            "VALUES (?, ?, ?, ?, ?) ON CONFLICT (username) DO NOTHING",
            (username, record["salt"], int(record["iterations"]), record["hash"], record["created"]),
        )
        return cur.rowcount == 1


# --------------------------------------------------------------------------
# sessions (keyed by the SHA-256 hash of the token, never the token)
# --------------------------------------------------------------------------

def put_session(token_hash: str, username: str, expires: float, now: float) -> None:
    init_schema()
    with _conn() as con:
        _run(con, "DELETE FROM pg_sessions WHERE expires <= ?", (now,))
        _run(
            con,
            "INSERT INTO pg_sessions (token_hash, username, expires) VALUES (?, ?, ?) "
            "ON CONFLICT (token_hash) DO UPDATE SET username = EXCLUDED.username, "
            "expires = EXCLUDED.expires",
            (token_hash, username, float(expires)),
        )


def get_session(token_hash: str) -> tuple | None:
    """Returns (username, expires) or None."""
    init_schema()
    with _conn() as con:
        row = _run(
            con, "SELECT username, expires FROM pg_sessions WHERE token_hash = ?",
            (token_hash,),
        ).fetchone()
    return None if row is None else (row[0], float(row[1]))


def delete_session(token_hash: str) -> bool:
    init_schema()
    with _conn() as con:
        cur = _run(con, "DELETE FROM pg_sessions WHERE token_hash = ?", (token_hash,))
        return cur.rowcount > 0


# --------------------------------------------------------------------------
# per-user data
# --------------------------------------------------------------------------

def _get_text(table: str, column: str, username: str) -> str | None:
    init_schema()
    with _conn() as con:
        row = _run(con, f"SELECT {column} FROM {table} WHERE username = ?", (username,)).fetchone()
    return None if row is None else row[0]


def _put_text(table: str, column: str, username: str, text: str) -> None:
    init_schema()
    with _conn() as con:
        _run(
            con,
            f"INSERT INTO {table} (username, {column}) VALUES (?, ?) "
            f"ON CONFLICT (username) DO UPDATE SET {column} = EXCLUDED.{column}",
            (username, text),
        )


def get_portfolio(username: str) -> str | None:
    """The portfolio as CSV text, or None."""
    return _get_text("pg_portfolios", "csv_text", username)


def put_portfolio(username: str, csv_text: str) -> None:
    _put_text("pg_portfolios", "csv_text", username, csv_text)


def get_theses(username: str) -> dict | None:
    text = _get_text("pg_theses", "json_text", username)
    return None if text is None else json.loads(text)


def put_theses(username: str, theses: dict) -> None:
    _put_text("pg_theses", "json_text", username, json.dumps(theses, indent=2))


def get_state(username: str) -> dict | None:
    text = _get_text("pg_state", "json_text", username)
    return None if text is None else json.loads(text)


def put_state(username: str, payload: dict) -> None:
    _put_text("pg_state", "json_text", username, json.dumps(payload, indent=2, default=str))


def delete_state(username: str) -> None:
    init_schema()
    with _conn() as con:
        _run(con, "DELETE FROM pg_state WHERE username = ?", (username,))


def append_verdicts(username: str, entries: list) -> None:
    """entries: dicts with ticker, timestamp, verdict, key_changes. Appended
    in one transaction; existing rows are never touched."""
    if not entries:
        return
    init_schema()
    with _conn() as con:
        for e in entries:
            _run(
                con,
                "INSERT INTO pg_verdicts (username, ticker, ts, verdict, key_changes) "
                "VALUES (?, ?, ?, ?, ?)",
                (username, e["ticker"], e["timestamp"], e.get("verdict"),
                 json.dumps(e.get("key_changes", []), default=str)),
            )


def list_verdicts(username: str, ticker: str) -> list:
    """Oldest first, in the same shape cache_store has always returned."""
    init_schema()
    with _conn() as con:
        rows = _run(
            con,
            "SELECT ts, verdict, key_changes FROM pg_verdicts "
            "WHERE username = ? AND ticker = ? ORDER BY id",
            (username, ticker),
        ).fetchall()
    return [
        {"timestamp": r[0], "verdict": r[1], "key_changes": json.loads(r[2] or "[]")}
        for r in rows
    ]


# --------------------------------------------------------------------------
# bridge to the path-based code (agents, orchestrator, views read files)
# --------------------------------------------------------------------------

def _users_dir() -> str:
    # same rule as user_store.users_dir(); repeated here so this module does
    # not import user_store (user_store imports this one).
    return os.environ.get("GUARDIAN_USERS_DIR", "users")


def user_from_path(path: str) -> str | None:
    """The username if path lies inside <users_dir>/<name>/, else None.
    Shared demo paths (results/, data/) and users/users.json give None."""
    if not path:
        return None
    try:
        rel = os.path.relpath(os.path.abspath(path), os.path.abspath(_users_dir()))
    except ValueError:  # different drive on Windows
        return None
    parts = rel.split(os.sep)
    if len(parts) < 2 or parts[0] in ("..", ".") or os.path.isabs(rel):
        return None
    return parts[0] if _USERNAME_RE.match(parts[0]) else None


def _write_text(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path) or ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def restore_user_files(username: str, paths: dict) -> list:
    """Recreate portfolio.csv and theses.json from the database when the
    local file is missing (fresh Render disk after a restart). A file that
    already exists is never overwritten. Checked once per user per process.
    Returns the names restored."""
    if not enabled():
        return []
    key = (_url(), os.path.abspath(paths["dir"]))
    if key in _restored:
        return []
    done = []
    if not os.path.exists(paths["portfolio"]):
        csv_text = get_portfolio(username)
        if csv_text is not None:
            _write_text(paths["portfolio"], csv_text)
            done.append("portfolio")
    if not os.path.exists(paths["theses"]):
        theses = get_theses(username)
        if theses is not None:
            _write_text(paths["theses"], json.dumps(theses, indent=2))
            done.append("theses")
    _restored.add(key)
    return done
