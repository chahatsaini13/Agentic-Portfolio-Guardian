# Project Roadmap — Agentic AI Portfolio Guardian

**Duration:** 9–10 weeks
**Team:** Member 1 (Chahat Saini), Member 2 (Navneet Sah)

Status legend: ✅ Completed · 🔄 In Progress · ⬜ Not Started

## Contrastive Learning Integration
Per supervisor's suggestion, we're incorporating contrastive learning at
points where the underlying task is fundamentally about similarity or
separation, rather than bolting it on everywhere it doesn't fit:

- **News relevance filtering (Week 3):** learn embeddings that pull
  thesis-relevant news closer together and push irrelevant news further
  apart, instead of relying on keyword overlap alone.
- **Sentiment tagging (Week 5):** fine-tune sentence embeddings
  contrastively (SimCSE-style, using Financial PhraseBank as labeled
  anchor pairs) so similar-sentiment financial text clusters together in
  embedding space — expected to outperform generic off-the-shelf
  embeddings on our benchmark.
- **Red-flag detection (Week 6):** treat this as anomaly detection —
  contrastively train embeddings so "routine business news" and
  "red-flag news" (management change, litigation, downgrades) separate
  into distinguishable clusters, supplementing rule-based keyword
  matching with a learned signal.
- **Evaluation (Week 9):** measure whether the contrastive embeddings
  actually improved separation/accuracy over the baseline (keyword-only /
  generic embeddings), using Financial PhraseBank labels as ground truth.
---

## Week 1 — Setup & Foundations
| Task | Owner |
|---|---|
| Repo structure, README, .gitignore, .env.example, requirements.txt | Member 1 |
| Set up Ollama locally and verify prompt/response pipeline | Member 1 |
| Research yfinance and NewsAPI, explore available endpoints | Member 2 |
| Learn LangGraph basics (nodes, edges, state management) | Both |
**Status: ✅ Completed**

## Week 2 — Investment Thesis Agent (Initial Prototype) 
| Task | Owner |
|---|---|
| Build stock price & fundamentals fetch using yfinance | Member 1 |
| Build basic news retrieval using NewsAPI | Member 1 |
| Design initial Ollama prompt to compare investment thesis with current market data | Member 1 |
| Run the prototype on 2–3 sample stocks | Member 1 |
| Prepare a working demo for supervisor review | Both |
**Pipeline:**
```
Get stock price & fundamentals from yfinance → Get relevant news using NewsAPI
→ Build combined prompt (thesis + fundamentals + news) → Send prompt to local Ollama model
→ Parse model response into structured JSON
```
**Status: ✅ Completed**

## Week 3 — Investment Thesis Agent (Refinement + Contrastive Filtering)
| Task | Owner |
|---|---|
| Collect thesis-relevant vs irrelevant news pairs for training data | Member 2 |
| Train/fine-tune contrastive embedding model on these pairs | Member 2 |
| Replace keyword-based news filtering with embedding-similarity filtering | Member 1 |
| Structure agent output (Thesis Holds / Weakened / Broken + reasoning) | Member 1 |
| Expand testing to 5–10 sample stocks and log results | Both |
| Write ADR: Why Ollama + Prompt Design, and why contrastive filtering over keyword matching | Member 2 |
**Pipeline:**
```
Get stock price & fundamentals from yfinance → Get news using NewsAPI
→ Embed thesis + news using contrastively-trained encoder
→ Keep news above similarity threshold, discard the rest → Build combined prompt
→ Send prompt to local Ollama model → Parse model response into JSON
→ Validate output matches expected structure
```
**Status: ✅ Completed**

## Week 4 — Portfolio Health Agent
| Task | Owner |
|---|---|
| Load sample portfolio (holdings, sectors, weights) | Member 1 |
| Compute diversification/concentration metrics | Member 1 |
| Flag over-exposure to a sector/stock | Member 2 |
| Output structured risk summary | Member 2 |
**Pipeline:**
```
Load sample portfolio (holdings, sectors, weights) → Compute weight of each sector/stock
→ Compute diversification/concentration score → Flag stocks/sectors that are over-exposed
→ Build structured risk summary
```
**Status: ✅ Completed**

## Week 5 — Market Intelligence Agent (with Contrastive Sentiment Tagging)
| Task | Owner |
|---|---|
| Pull live market/news updates per holding | Member 1 |
| Fine-tune sentence embeddings contrastively using Financial PhraseBank | Member 2 |
| Tag sentiment using contrastive embedding space (nearest-cluster match) | Member 2 |
| Summarize relevant developments using LLM | Member 1 |
| Compare contrastive tagging accuracy vs generic embedding baseline | Both |
**Pipeline:**
```
Get recent news for each holding → Embed news using contrastively fine-tuned
sentence encoder → Tag sentiment via nearest cluster in embedding space
→ Compare against Financial PhraseBank labels for accuracy
→ Summarize key developments using local LLM → Build structured summary output
```
**Status: ✅ Completed**

## Week 6 — Early Warning Agent (Contrastive Anomaly Detection)
| Task | Owner |
|---|---|
| Label sample of "routine" vs "red-flag" news for training pairs | Member 1 |
| Train contrastive embeddings to separate routine vs red-flag news | Member 2 |
| Combine contrastive signal with rule-based keyword detection | Member 1 |
| Score severity/urgency of each flag using LLM | Member 2 |
| Output structured alerts | Both |
| Prepare demo of all 4 agents (individually) for supervisor review | Both |
**Pipeline:**
```
Get recent news for each holding → Embed news using contrastively trained encoder
→ Flag news that falls in the "red-flag" cluster (anomaly signal)
→ Cross-check against rule-based keyword detection → Score severity/urgency using LLM
→ Build structured alert output
```
**Status: ✅ Completed**

## Week 7 — Orchestrator Agent (LangGraph Integration)
| Task | Owner |
|---|---|
| Define LangGraph state graph connecting all 4 agents | Member 1 |
| Merge outputs into one coherent per-stock + per-portfolio insight | Member 1 |
| Handle agent failures/timeouts gracefully | Member 1 |
```
Define shared state structure for LangGraph → Add each of the 4 agents as a graph node
→ Connect nodes in the right order/logic → Run the full graph
→ Merge all agent outputs into one combined insight → Handle failures/timeouts gracefully
```
*Future enhancement (post-MVP): Add a self-reflection step to agent outputs (Reflexion-style): after Ollama returns a verdict, a second pass checks whether the reasoning actually cites specific data/news points vs being generic, and re-prompts if weak. Natural fit once Orchestrator exists.*
**Status: ✅ Completed**

## Week 8 — Dashboard / UI Layer
| Task | Owner |
|---|---|
| Decide + set up UI framework (Streamlit) | Member 1 |
| Design views: thesis status, portfolio health, alerts feed | Member 1 |
| Wire Orchestrator's JSON output into the UI | Both |

Scope grew beyond the original 3-view plan into 9 pages: Dashboard,
Portfolio, Risk, Thesis, Markets, Early Warning, Rebalancing, Reports,
Settings — a single combined Dashboard overview plus separate detail
pages per agent/topic, rather than one flat 3-section view.
A History page was added later, so the dashboard now has 10 pages.
**Pipeline:**
```
Load Orchestrator's combined JSON output (final_state["final_output"])
→ Render single combined Dashboard (summary across all agents)
→ Route to separate detail pages per topic: Portfolio, Risk, Thesis, Markets, Early Warning, Rebalancing, Reports
→ Settings page for configuration
→ Shared glass-panel UI pattern across all pages
```
**Status: ✅ Completed**

## Week 9 — Evaluation (incl. Contrastive Embedding Quality)
| Task | Owner |
|---|---|
| ✅ Validate sentiment agent accuracy against Financial PhraseBank — see ADR 0011 | Member 2 |
| ✅ Measure contrastive embedding separation quality (e.g. cluster purity/silhouette score) vs generic embedding baseline — see ADR 0011 | Member 2 |
| ✅ Backtest thesis-flip detection on historical NSE data (1990–2021) — fundamentals-only pilot (6 cases) see ADR 0012; scaled run (27 cases) see ADR 0014 (`docs/decisions/0014-scaled-backtest.md`) | Member 1 |
| Document results in `docs/decisions/` | Both |
| Full end-to-end demo for supervisor review | Both |
**Pipeline:**
```
Load evaluation dataset (Financial PhraseBank / historical NSE data)
→ Run agent on the dataset → Compute accuracy/backtest metrics
→ Compare contrastive-embedding results vs generic-embedding baseline
→ Log results and findings as an ADR
```
**Status: ✅ Completed**

## Week 10 — Polish & Submission (buffer week)
| Task | Owner |
|---|---|
| Clean up code, add docstrings/comments | Both |
| ✅ Finalize README with screenshots/demo GIF | Member 1 |
| Record demo video (if required for viva) | Member 2 |
| Final push + tag release (v1.0) | Both |

Additional polish already completed ahead of this week's original scope:
- `.env.example` fix
- Ollama timeout fix (`timeout=300` across all four agent files)
- Failure-mode validation doc (`docs/validation/failure_mode_testing.md`)
**Status: 🔄 In progress**

---

## Remaining Work (as of 5 Dec 2026)

Split: Navneet takes backtest / data / database; Chahat takes UI / docs / demo.

| Item | Owner | Status |
|---|---|---|
| "Not investment advice" notice on every page | Chahat | ✅ Done |
| History page UI (`views/history.py`) | Chahat | ✅ Done: shows saved verdicts per ticker for the logged-in account (manual smoke test passed) |
| Run history storage (`src/db.py`: `save_run`, `load_history`) | Navneet | Merged, but not wired into the app (nothing calls it yet) |
| New 50-case backtest (new numbers to be added once available) | Navneet | ⏳ Pending |
| Demo script + screenshots for the presentation | Chahat | ⏳ Pending |
| Login, sign-up, demo user, first-time setup, per-account folders | Chahat | ✅ Done (manual smoke test passed on Windows; demo-grade security, see Known limitations) |
| Faster Run Full Analysis (parallel holdings) | Chahat | ✅ Parallel mode merged (PR 16). Further speed-up with Navneet; 5 min target not met yet |
| Code cleanup / docstrings, demo video, v1.0 tag | Both | ⏳ Pending |

---

## Known limitations and measured timings (as of 5 Dec 2026)

- Refreshing the browser page logs the user out (session state is per browser tab). Fix planned.
- Startup: about 2-3 minutes from streamlit run app.py to the login page on the development laptop (Windows laptop; the MacBook below took 9 s, cause of the difference not identified).
- On a MacBook (Python 3.11, llama3.2 on GPU, 8 holdings, 6 Dec 2026, stopwatch): startup 9 s (2 launches); Run Full Analysis about 3 min with the startup scheduled run disabled and 2 min 22 s with default settings (1 run each; run order not randomized, cache state not controlled).
- Measured: 2 holdings, one profile run per setting, one machine: 209.8 s with 1 worker, 153.0 s with 4 workers (scripts/profile_run.py).
- Measured: one end-to-end run from the command to results on screen, existing account, startup included: 12 min 15 s. The analysis part alone was not timed.
- Verified 6 Dec 2026: Run Full Analysis with Ollama stopped (docs/validation/ollama_down_test_2026-12-06.md).
- Not yet verified: whether parallel and sequential runs give the same verdicts.

---

## BTP Part 2 — Extension: Entity-Level Sentiment Generalization

**Note:** This is a separate extension track, distinct from the core-scope
Week 9 backtest task above — kept in its own section specifically to avoid
the two being confused with each other again (this mix-up already happened
once in an earlier supervisor discussion).

**Goal:** Extend the existing contrastive sentiment model
(`sentiment_tagger.py`, ADR 0006) from sentence-level (trained on Financial
PhraseBank) to entity-level sentiment. This addresses a real gap in the
current model: a single headline mentioning multiple companies with
conflicting sentiment (e.g. "X gains as rival Y struggles") cannot be
correctly tagged by a sentence-level model, since it can only assign one
sentiment label to the whole sentence.

**Datasets:**
- **SEntFiN 1.0** — 10,753 entity-tagged financial headlines. Used as
  training data for building entity-level contrastive triplets (same
  anchor/positive/negative shape as `build_sentiment_pairs.py`, adapted to
  anchor on an (entity, headline) pair instead of the headline alone).
- **FiQA 2018** — 1,173 headlines. Held out entirely as a cross-dataset
  generalization test (never touched during training), so the resulting
  accuracy number reflects generalization to a genuinely different source,
  not just a held-out split of the same dataset.

**Method:** Same triplet-construction + `MultipleNegativesRankingLoss`
fine-tuning approach used for the existing sentiment model
(`build_sentiment_pairs.py` / ADR 0006), adapted so anchors are
entity-level (a specific company mention within a headline) rather than
whole-sentence.

**Key papers/references:**
- FinEntity (arXiv:2310.12406)
- FinBERT (arXiv:1908.10063)
- SEntFiN dataset paper

**Status: ⬜ Not Started** — planning stage only right now.

---
