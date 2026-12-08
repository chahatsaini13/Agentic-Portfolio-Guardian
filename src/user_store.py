"""Minimal per-user storage for the Streamlit app.

No Streamlit imports here, so everything in this file can be tested
without a browser.

What it does
- Accounts: username + password. Passwords are never stored; only a
  random salt and a PBKDF2-HMAC-SHA256 hash are kept in users/users.json.
- Per-user folder users/<username>/ holding that user's portfolio.csv,
  theses.json, latest_state.json and verdict_history/.
- Validation of an uploaded portfolio CSV (columns ticker, sector, weight).

This is demo-grade authentication: no email verification, no password
reset, no rate limiting, and the app is meant to run on one machine.
The whole users/ folder is git-ignored. Never commit it.
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import shutil
import tempfile
from datetime import datetime, timezone

from src import storage

DEMO_USER = "__demo__"          # session marker for "no account, sample data"
MIN_PASSWORD_LEN = 8
MAX_HOLDINGS = 12               # every holding costs several LLM calls
PBKDF2_ITERATIONS = 600_000

SAMPLE_PORTFOLIO_PATH = os.path.join("data", "sample_portfolio.csv")
SAMPLE_THESES_PATH = os.path.join("data", "theses.json")

_USERNAME_RE = re.compile(r"^[a-z0-9_]{3,20}$")
_TICKER_RE = re.compile(r"^[A-Z0-9&\-]{1,20}(\.[A-Z]{1,3})?$")
_REQUIRED_COLUMNS = ("ticker", "sector", "weight")
_OPTIONAL_COLUMNS = ("asset_class", "theme")

CSV_TEMPLATE = (
    "ticker,sector,weight\n"
    "TCS.NS,IT,40\n"
    "HDFCBANK.NS,Banking,35\n"
    "ITC.NS,FMCG,25\n"
)


# --------------------------------------------------------------------------
# locations
# --------------------------------------------------------------------------

def users_dir() -> str:
    return os.environ.get("GUARDIAN_USERS_DIR", "users")


def _users_file() -> str:
    return os.path.join(users_dir(), "users.json")


def normalize_username(username: str) -> str:
    return (username or "").strip().lower()


def user_paths(username: str) -> dict:
    """All per-user file locations. Raises ValueError for any username that
    is not a plain [a-z0-9_] name, so a crafted name can never point
    outside users/."""
    name = normalize_username(username)
    if not _USERNAME_RE.match(name):
        raise ValueError("invalid username")
    base = os.path.join(users_dir(), name)
    paths = {
        "dir": base,
        "portfolio": os.path.join(base, "portfolio.csv"),
        "theses": os.path.join(base, "theses.json"),
        "state": os.path.join(base, "latest_state.json"),
        "history_dir": os.path.join(base, "verdict_history"),
    }
    if storage.enabled():
        storage.restore_user_files(name, paths)
    return paths


def has_portfolio(username: str) -> bool:
    try:
        return os.path.exists(user_paths(username)["portfolio"])
    except ValueError:
        return False


# --------------------------------------------------------------------------
# atomic file helpers
# --------------------------------------------------------------------------

def _atomic_write(path: str, text: str) -> None:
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


def _load_users() -> dict:
    path = _users_file()
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _save_users(users: dict) -> None:
    _atomic_write(_users_file(), json.dumps(users, indent=2))


# --------------------------------------------------------------------------
# accounts
# --------------------------------------------------------------------------

def _hash_password(password: str, salt: bytes, iterations: int) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, iterations
    ).hex()


def register_user(username: str, password: str) -> tuple[bool, str]:
    name = normalize_username(username)
    if not _USERNAME_RE.match(name):
        return False, "Username must be 3-20 characters: letters, digits or underscore."
    if len(password or "") < MIN_PASSWORD_LEN:
        return False, f"Password must be at least {MIN_PASSWORD_LEN} characters."
    users = {} if storage.enabled() else _load_users()
    if name in users:
        return False, "That username is already taken."
    salt = secrets.token_bytes(16)
    record = {
        "salt": salt.hex(),
        "iterations": PBKDF2_ITERATIONS,
        "hash": _hash_password(password, salt, PBKDF2_ITERATIONS),
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    if storage.enabled():
        if not storage.create_user(name, record):
            return False, "That username is already taken."
    else:
        users[name] = record
        _save_users(users)
    os.makedirs(user_paths(name)["dir"], exist_ok=True)
    return True, "Account created."


def verify_user(username: str, password: str) -> bool:
    name = normalize_username(username)
    record = storage.get_user(name) if storage.enabled() else _load_users().get(name)
    if record is None:
        # do the same amount of work so timing does not reveal whether the
        # username exists
        _hash_password(password or "", b"\x00" * 16, PBKDF2_ITERATIONS)
        return False
    expected = record["hash"]
    actual = _hash_password(
        password or "", bytes.fromhex(record["salt"]), int(record["iterations"])
    )
    return hmac.compare_digest(expected, actual)


# --------------------------------------------------------------------------
# portfolio CSV
# --------------------------------------------------------------------------

def parse_portfolio(raw: bytes) -> tuple[list, list]:
    """Validate an uploaded portfolio CSV.

    Returns (rows, errors). rows is a list of dicts with keys ticker, sector,
    weight (float, in percent) plus asset_class / theme when present. If
    errors is non-empty, rows must not be used."""
    errors: list[str] = []
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return [], ["The file is not valid UTF-8 text. Save it as a plain CSV."]

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        return [], ["The file is empty."]
    header = {(h or "").strip().lower(): h for h in reader.fieldnames}
    missing = [c for c in _REQUIRED_COLUMNS if c not in header]
    if missing:
        return [], [
            "Missing column(s): " + ", ".join(missing)
            + ". The header must contain ticker, sector, weight."
        ]

    rows, seen = [], set()
    for line_no, raw_row in enumerate(reader, start=2):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw_row.items()}
        if not any(row.values()):
            continue  # blank line
        ticker = row.get("ticker", "").upper()
        sector = row.get("sector", "")
        if not _TICKER_RE.match(ticker):
            errors.append(f"Line {line_no}: '{row.get('ticker', '')}' is not a valid ticker (example: TCS.NS).")
            continue
        if ticker in seen:
            errors.append(f"Line {line_no}: {ticker} appears more than once.")
            continue
        if not sector:
            errors.append(f"Line {line_no}: sector is empty for {ticker}.")
            continue
        try:
            weight = float(row.get("weight", ""))
        except ValueError:
            errors.append(f"Line {line_no}: weight '{row.get('weight', '')}' for {ticker} is not a number.")
            continue
        if not (0 < weight <= 100):
            errors.append(f"Line {line_no}: weight for {ticker} must be above 0 and at most 100.")
            continue
        seen.add(ticker)
        item = {"ticker": ticker, "sector": sector, "weight": weight}
        for col in _OPTIONAL_COLUMNS:
            if row.get(col):
                item[col] = row[col]
        rows.append(item)

    if errors:
        return [], errors
    if not rows:
        return [], ["No holdings found in the file."]
    if len(rows) > MAX_HOLDINGS:
        return [], [f"At most {MAX_HOLDINGS} holdings are supported (found {len(rows)}); each holding runs several LLM calls."]
    total = sum(r["weight"] for r in rows)
    if abs(total - 100) > 1:
        return [], [f"Weights add up to {total:.2f}%. They must add up to 100% (+/- 1)."]
    return rows, []


def _rows_to_csv(rows: list) -> str:
    cols = list(_REQUIRED_COLUMNS) + [
        c for c in _OPTIONAL_COLUMNS if any(c in r for r in rows)
    ]
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    for r in rows:
        w = r["weight"]
        writer.writerow({**r, "weight": int(w) if float(w).is_integer() else w})
    return buf.getvalue()


def save_portfolio(username: str, rows: list) -> None:
    """Store a validated portfolio for the user. The user's previous analysis
    state belongs to the old portfolio, so it is cleared. Theses of tickers
    that are no longer held are dropped. Verdict history is kept."""
    paths = user_paths(username)
    text = _rows_to_csv(rows)
    if storage.enabled():
        name = normalize_username(username)
        storage.put_portfolio(name, text)
        storage.delete_state(name)
    _atomic_write(paths["portfolio"], text)
    if os.path.exists(paths["state"]):
        os.remove(paths["state"])
    held = {r["ticker"] for r in rows}
    theses = load_theses(username)
    save_theses(username, {t: v for t, v in theses.items() if t in held})


def read_portfolio(username: str) -> list:
    path = user_paths(username)["portfolio"]
    if not os.path.exists(path):
        return []
    with open(path, "rb") as f:
        rows, errors = parse_portfolio(f.read())
    return [] if errors else rows


# --------------------------------------------------------------------------
# theses
# --------------------------------------------------------------------------

def load_theses(username: str) -> dict:
    path = user_paths(username)["theses"]
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_theses(username: str, theses: dict) -> None:
    """Blank theses are not stored, so a holding without a thesis is reported
    as missing by the pipeline instead of being judged against an empty text."""
    clean = {
        str(t): str(v).strip() for t, v in theses.items() if str(v).strip()
    }
    path = user_paths(username)["theses"]
    if storage.enabled():
        storage.put_theses(normalize_username(username), clean)
    _atomic_write(path, json.dumps(clean, indent=2))


def copy_sample(username: str) -> None:
    """Give a new account the project's sample portfolio and theses."""
    paths = user_paths(username)
    if storage.enabled():
        name = normalize_username(username)
        with open(SAMPLE_PORTFOLIO_PATH, encoding="utf-8-sig", newline="") as f:
            storage.put_portfolio(name, f.read())
        if os.path.exists(SAMPLE_THESES_PATH):
            with open(SAMPLE_THESES_PATH, encoding="utf-8") as f:
                storage.put_theses(name, json.load(f))
        storage.delete_state(name)
    os.makedirs(paths["dir"], exist_ok=True)
    shutil.copyfile(SAMPLE_PORTFOLIO_PATH, paths["portfolio"])
    if os.path.exists(SAMPLE_THESES_PATH):
        shutil.copyfile(SAMPLE_THESES_PATH, paths["theses"])
    if os.path.exists(paths["state"]):
        os.remove(paths["state"])
