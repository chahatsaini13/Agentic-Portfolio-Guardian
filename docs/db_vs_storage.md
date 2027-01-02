# src/db.py vs src/storage.py (issue 16)

| | `src/db.py` | `src/storage.py` |
|---|---|---|
| Used by | nothing | user_store, session_tokens, cache_store |
| Backends | SQLite | PostgreSQL or SQLite (`DATABASE_URL`) |
| Per user | no | yes |
| Verdict history | `verdicts` | `pg_verdicts` (per user) |
| Other data | run list, portfolio weights per run, theses | accounts, sessions, portfolio, theses, latest state |
| Tests | none | yes |

**Recommendation: delete `src/db.py`.** Wiring it in would create a second history with
no username, mixing accounts, in a local file that the hosted demo loses on restart.
The one thing only it keeps is portfolio weights per run. If that is wanted later, add
it to `storage.py` with a username column.

Deleting also means updating the mentions in `README.md` (Chahat's issue 19) and in the
`storage.py` docstring. **Not done: waiting for Navneet's decision.**
