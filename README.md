# Agentic AI Portfolio Guardian

Retail investors usually buy a stock based on a thesis (e.g. "this company
will benefit from EV adoption"), but rarely revisit whether that thesis
still holds as news, fundamentals, and market conditions change. This
project builds a multi-agent system that continuously re-checks the
original reasoning behind each holding using live market data, financial
news, and portfolio composition — surfacing what has changed and why,
**without issuing direct buy/sell recommendations**.

## Architecture

```mermaid
graph TD
    A[Investment Thesis Agent] --> O[Orchestrator Agent]
    B[Portfolio Health Agent] --> O
    C[Market Intelligence Agent] --> O
    D[Early Warning Agent] --> O
    O --> V[Verification Agent]
    V --> U[Streamlit Dashboard]
```

Four specialized agents and a verification step, coordinated by a central
Orchestrator built with LangGraph (`src/orchestrator.py`) so state and control
flow between agents stays explicit and traceable. Portfolio Health runs
alongside a shared news fetch; Thesis, Market Intelligence and Early Warning
then run in parallel; Verification runs after all of them, and Merge is last
— and each node catches its own failures (Ollama unreachable, missing
thesis, no news) and records them in a shared `errors` list rather than
crashing the run, so partial results still make it to the dashboard. See
`docs/decisions/` for the ADR behind each agent and `app.py` for how the
merged output is rendered.

| Agent | Role | Status |
|---|---|---|
| Investment Thesis Agent | Tracks whether the original reason a user invested still holds against current data | Completed |
| Portfolio Health Agent | Evaluates diversification and risk exposure across the full portfolio | Completed |
| Market Intelligence Agent | Reads live news/market updates and summarizes what's relevant to each holding | Completed |
| Early Warning Agent | Flags red flags: management changes, litigation, credit downgrades | Completed |
| Verification Agent | Flags and counts claims in the agents' writing that their inputs do not support | Completed |
| Orchestrator Agent | Combines all four agents' outputs into one coherent, user-facing insight via LangGraph | Completed |

## Tech stack
- Python 3.x
- LangGraph (agent orchestration)
- LLM: Ollama v0.32.4 (Local) — `llama3.2:latest`
- Embeddings: sentence-transformers, contrastively fine-tuned relevance model
  hosted on Hugging Face Hub
- Data: yfinance, NewsAPI
- Dashboard/UI: Streamlit + Plotly

## Relevance filtering
News is filtered for relevance to each investment thesis using embedding
similarity rather than keyword matching, which fails on "hard negative"
cases (news about the same company that's unrelated to the specific
thesis). A contrastively fine-tuned model
(`navneet11/contrastive-relevance-v1`, hosted privately on Hugging Face
Hub) replaced an initial generic-embedding placeholder after evaluation
showed clean separation between relevant and irrelevant news, including
on hard negatives. See `docs/decisions/0002-...MD` and
`docs/decisions/0003-...MD` for the full methodology and evaluation.

## Data sources
- Live market/news: yfinance (NSE/BSE), NewsAPI
- Financial PhraseBank (~4,840 expert-labeled sentences) — sentiment benchmark
- Historical NSE data (1,700+ stocks, 1990–2021) — backtesting


## Evaluation

Full methodology and per-fold numbers are in `docs/decisions/0011-evaluation-vader-clustering-loto-breakdown.md`.

### Sentiment tagging (Financial PhraseBank, 970 held-out sentences)
| Method | Accuracy |
|---|---|
| VADER (lexicon, ±0.05 cutoff) | 52.99% (514/970) |
| Generic embedding (untrained, nearest-centroid) | 65.36% (634/970) |
| Contrastive embedding (fine-tuned, nearest-centroid) | **83.71% (812/970)** |

Notably, VADER scores *below* the untrained generic-embedding baseline -
not the result you'd expect from a purpose-built sentiment tool. Most
likely cause: VADER's lexicon is tuned for informal/social-media text,
while PhraseBank sentences use flat financial language that doesn't
trigger it well, especially the majority `neutral` class. Not
root-caused further (e.g. no per-class VADER confusion matrix yet).

### Embedding clustering quality (same val set)
| Metric | Baseline (generic) | Contrastive (fine-tuned) |
|---|---|---|
| Silhouette (vs true labels) | -0.0058 | 0.3133 |
| Silhouette (vs KMeans clusters) | 0.0681 | 0.4525 |
| Purity (KMeans k=3 vs true labels) | 0.5938 | 0.8258 |

The baseline's near-zero silhouette means the 3 sentiment classes are
essentially unseparated in the untrained embedding space - consistent
with its weaker classification accuracy above.

### Relevance model: LOTO per-fold, easy vs hard negatives
Average across 8 leave-one-thesis-out folds: **96.88% combined**
(matches ADR 0003's original blended number), but broken down:
- Easy negatives: **100%** in every fold
- Hard negatives: **93.75% average**, but not uniform - `t6_adanigreen_renewables`
  (91.7%), `t7_itc_fmcg` (75.0%), and `t8_dlf_realestate` (83.3%) are
  meaningfully weaker than the other 5 folds, which hit 100% hard-negative
  accuracy.

This means the strong headline number hides a real, uneven weak spot
specifically on the same-company/thesis-irrelevant case the model was
built to handle - not yet root-caused (small 12-triplet-per-fold sample,
or something specific to those sectors/theses). Flagged as an open item,
not treated as resolved.

## Limitations
- NewsAPI free tier restricts article recency and request volume
- yfinance can be inconsistent/rate-limited for NSE/BSE tickers
- When no news passes the filter and revenue growth or profit margin is
  missing, code returns `INSUFFICIENT_EVIDENCE` without asking the thesis LLM.
  Other cases of thin data still go to the LLM, which may sound more confident
  than the data supports
- Contrastive relevance model trained on a small dataset (8 investment
  theses) - strong held-out evaluation results, but not yet validated at scale
- Not intended as investment advice; outputs are informational only
- Verification only flags and counts. It raised false alarms and missed
  unsupported claims in trial runs, and its accuracy has not been measured
- The full pipeline has been run end to end only with Ollama and
  `llama3.2`; other models and providers are untested
- The small local model sometimes returns malformed JSON; the parsers fall
  back to regex recovery or raw text (observed in a full run)
- News coverage from NewsAPI is sparse for some tickers
- Login is demo-grade: passwords are stored as salted hashes, but there is no
  email verification, password reset or rate limiting, and the app is meant to
  run locally, not to be exposed to the internet
- Refreshing the browser page logs the user out (session state is per browser tab)
- Startup takes about 2-3 minutes before the login page appears on the development laptop (Windows laptop; the MacBook below took 9 s, cause of the difference not identified)
- On a MacBook (Python 3.11, llama3.2 on GPU, 8 holdings, 6 Dec 2026, stopwatch): startup 9 s (2 launches); Run Full Analysis about 3 min with the startup scheduled run disabled and 2 min 22 s with default settings (1 run each; run order not randomized, cache state not controlled).
- Speed, measured on one machine: 2 holdings took 209.8 s with 1 worker and 153.0 s with 4 workers (one profile run each); one end-to-end run from the command to results took 12 min 15 s including startup

## Decision log
Every meaningful design decision is recorded in `docs/decisions/` as an
ADR (Architecture Decision Record) — see `docs/decisions/template.md` for
the format. Read these before making changes; they capture *why*, not just
*what*.

Real-run validation notes (spot-checks, failure-mode testing) are recorded
separately in `docs/validation/`.

## Project structure
```
app.py                  Streamlit entry point: login gate, first-time setup gate, page routing
views/                  one module per dashboard page, plus auth.py (login / sign-up),
                        onboarding.py (portfolio CSV + theses) and account.py (user Settings)
src/agents/             individual agent implementations
src/orchestrator.py     LangGraph orchestrator wiring all 4 agents together
src/llm_client.py       single entry point for every LLM call (Ollama by default)
src/cache_store.py      latest-state cache and per-ticker verdict history
src/user_store.py       accounts, per-user folders, portfolio CSV validation
src/db.py               SQLite storage for runs and history (not wired into the app yet)
scripts/                model training, evaluation and backtest scripts
data/                   datasets, sample portfolio and sample theses
results/                backtest outputs (evidence for the report)
users/                  one folder per account (git-ignored, created at runtime)
docs/decisions/         ADRs - one file per decision
requirements.txt
.env.example            copy to .env and fill in your API keys
```


## Setup

1. Install the Python dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Install Ollama and pull the model:
   ```
   ollama pull llama3.2
   ollama list
   ```
   The model name in your `.env` (`OLLAMA_MODEL`) must match exactly what
   `ollama list` shows (e.g. `llama3.2:latest`). If it doesn't match, Ollama
   returns a 404.

3. Create your `.env` from the template and fill in your keys:
   ```
   cp .env.example .env        # macOS / Linux
   copy .env.example .env      # Windows
   ```
   - `NEWSAPI_KEY`: your NewsAPI key
   - `OLLAMA_MODEL`: set to `llama3.2` (the model this project was run with)
   - `LLM_PROVIDER`: optional, defaults to `ollama`. `api` uses a hosted
     model; see `.env.example` for the other settings it needs.
   - `LLM_MAX_CONCURRENCY`: optional, LLM calls in flight at once (default 1
     for Ollama, 2 for `api`).
   - `GUARDIAN_MAX_WORKERS`: optional, how many holdings each agent step
     processes at the same time (default 4). Use 1 to process
     holdings one at a time (the agents still run in parallel). `python scripts/profile_run.py` shows where the time goes.

   Never commit `.env`.

4. Hugging Face access: the relevance model
   (`navneet11/contrastive-relevance-v1`) is hosted in a private repo. You
   need a Hugging Face account that has been granted access to it, and you
   must be logged in on your machine (`huggingface-cli login`, or
   `hf auth login` on newer versions of `huggingface_hub`).

## Running the full app
Make sure Ollama is running (`ollama serve`, or the desktop app) before
starting the dashboard — the Thesis and Market Intelligence sections
depend on it for reasoning/summaries; the app still runs and degrades
gracefully if Ollama is unreachable, but you'll only see Portfolio
Health populated.

```
streamlit run app.py
```

The app opens with a single-screen **Dashboard** page (portfolio health
score, allocation, performance/risk, market pulse, alert strip) that's
intentionally non-scrolling — it's meant to be read at a glance. Click
"Run Full Analysis" to trigger a full orchestrator run across every
holding in the portfolio (this calls Ollama multiple times per holding,
so it can take a few minutes on CPU).

Full per-holding detail — thesis reasoning, market sentiment/summary, and
red-flag alerts — lives on the separate **Thesis** page, reachable via
the sidebar or the "View full thesis monitor →" link on the dashboard.
A **Settings** page lets you point at a different portfolio CSV, edit
per-ticker theses, and toggle whether live price history / market
metadata get fetched (useful for faster iteration during development).

You can also run the orchestrator standalone without the UI, for faster
debugging:
```
python -m src.orchestrator --file data/sample_portfolio.csv
python -m src.orchestrator --file data/sample_portfolio.csv --no-prices --no-market
```


## Accounts, first-time setup and demo mode

When the app opens you see a login screen with three options: **Log in**,
**Create account**, or **Continue as demo user (sample portfolio)**.

- **First-time users** are taken through two steps. Step 1: upload a
  portfolio CSV with the columns `ticker, sector, weight` (weights are
  percentages that add up to 100, at most 12 holdings; a template can be
  downloaded on the page), or use the sample portfolio. Step 2: write one
  sentence per holding about why you bought it (optional, can be edited later
  under **Settings**).
- **Every account has its own data** in `users/<username>/`
  (`portfolio.csv`, `theses.json`, `latest_state.json`, `verdict_history/`).
  The `users/` folder is git-ignored; never commit it.
- **Run Full Analysis** on an account runs on that account's portfolio and
  theses, and saves its latest result and its verdict history. The
  **History** page shows that account's past verdicts per ticker.
- **Demo mode** uses `data/sample_portfolio.csv`, `data/theses.json` and the
  shared `results/` cache, with the background scheduler, exactly as before.
- Sessions are per browser tab: refreshing the page logs you out.
