"""SQLite storage for runs, portfolio snapshots, theses and verdict history.

Interface:
    save_run(final_state) -> None
    load_history(ticker)  -> list[{timestamp, verdict, key_changes}]   (oldest first)

key_changes is NOT in final_state["final_output"] (merge_node drops it), so it
is read from final_state["per_holding_results"][ticker]["thesis_agent"].
"""
import json
import os
import sqlite3
import datetime

DEFAULT_DB_PATH = "results/guardian.db"


def _db_path() -> str:
    return os.environ.get("GUARDIAN_DB_PATH", DEFAULT_DB_PATH)


def _connect() -> sqlite3.Connection:
    path = _db_path()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS portfolios (
            run_id INTEGER NOT NULL REFERENCES runs(id),
            ticker TEXT NOT NULL,
            sector TEXT,
            weight REAL
        );
        CREATE TABLE IF NOT EXISTS theses (
            ticker TEXT PRIMARY KEY,
            thesis_text TEXT,
            updated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS verdicts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL REFERENCES runs(id),
            ticker TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            verdict TEXT,
            key_changes TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_verdicts_ticker ON verdicts(ticker, timestamp);
    """)
    return conn


def save_run(final_state: dict) -> None:
    ts = datetime.datetime.now().isoformat(timespec="seconds")
    holdings = final_state.get("holdings") or []
    theses = final_state.get("theses") or {}
    final_output = final_state.get("final_output") or {}
    merged = {h["ticker"]: h for h in final_output.get("per_holding", [])}
    raw = final_state.get("per_holding_results") or {}

    conn = _connect()
    try:
        with conn:  # one transaction: all rows or none
            run_id = conn.execute("INSERT INTO runs(timestamp) VALUES (?)", (ts,)).lastrowid
            for h in holdings:
                t = h["ticker"]
                conn.execute("INSERT INTO portfolios(run_id, ticker, sector, weight) VALUES (?,?,?,?)",
                             (run_id, t, h.get("sector"), h.get("weight")))
                if t in theses:
                    conn.execute(
                        "INSERT INTO theses(ticker, thesis_text, updated_at) VALUES (?,?,?) "
                        "ON CONFLICT(ticker) DO UPDATE SET thesis_text=excluded.thesis_text, "
                        "updated_at=excluded.updated_at", (t, theses[t], ts))
                thesis_raw = (raw.get(t) or {}).get("thesis_agent") or {}
                conn.execute(
                    "INSERT INTO verdicts(run_id, ticker, timestamp, verdict, key_changes) VALUES (?,?,?,?,?)",
                    (run_id, t, ts, (merged.get(t) or {}).get("thesis_status"),
                     json.dumps(thesis_raw.get("key_changes", []))))
    finally:
        conn.close()


def load_history(ticker: str) -> list:
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT timestamp, verdict, key_changes FROM verdicts WHERE ticker=? ORDER BY id",
            (ticker,)).fetchall()
    finally:
        conn.close()
    return [{"timestamp": r[0], "verdict": r[1], "key_changes": json.loads(r[2] or "[]")} for r in rows]
