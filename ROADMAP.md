# Project Roadmap: Agentic AI Portfolio Guardian

**Duration:** 15 weeks · **Team:** Chahat Saini, Navneet Sah
**Goal:** deploy the full web app, finish BTP Part 2 and draft the conference paper.

**Legend:** ✅ Done · 🔄 Partly done · ⬜ Left

## Overview
| Weeks | Phase | Status |
|---|---|---|
| 1–9 | Core system and evaluation | ✅ Completed |
| 10–11 | Polish, accounts, hosting | 🔄 Mostly done |
| 12–15 | BTP Part 2: fixes, experiments, deployment, paper (30 Dec – 26 Jan) | ⬜ Left |

## Week 1: Setup and foundations
**Status: ✅ Completed**

| Task | Owner | Status |
|---|---|---|
| Repo structure and dependencies, Ollama pipeline | Chahat | ✅ |
| yfinance and NewsAPI research | Navneet | ✅ |
| LangGraph basics | Both | ✅ |

## Week 2: Investment Thesis Agent prototype
**Status: ✅ Completed**

| Task | Owner | Status |
|---|---|---|
| Price, fundamentals and news fetch; first prompt; sample runs | Chahat | ✅ |
| Supervisor demo | Both | ✅ |

## Week 3: Thesis Agent and contrastive news filter
**Status: ✅ Completed**

| Task | Owner | Status |
|---|---|---|
| Training pairs and contrastive relevance model, ADR | Navneet | ✅ |
| Embedding filter and structured verdict | Chahat | ✅ |
| Testing on more stocks | Both | ✅ |

## Week 4: Portfolio Health Agent
**Status: ✅ Completed**

| Task | Owner | Status |
|---|---|---|
| Portfolio loading, diversification and concentration metrics | Chahat | ✅ |
| Over-exposure flags and risk summary | Navneet | ✅ |

## Week 5: Market Intelligence Agent
**Status: ✅ Completed**

| Task | Owner | Status |
|---|---|---|
| Live news per holding and LLM summary | Chahat | ✅ |
| Contrastive sentiment model and tagging | Navneet | ✅ |
| Comparison with generic embedding | Both | ✅ |

## Week 6: Early Warning Agent
**Status: ✅ Completed**

| Task | Owner | Status |
|---|---|---|
| Red-flag labels and keyword rules | Chahat | ✅ |
| Embedding detector and severity scoring | Navneet | ✅ |
| Structured alerts, four-agent demo | Both | ✅ |

## Week 7: Orchestrator
**Status: ✅ Completed**

| Task | Owner | Status |
|---|---|---|
| LangGraph state graph, merged output, failure handling | Chahat | ✅ |

## Week 8: Dashboard
**Status: ✅ Completed**

| Task | Owner | Status |
|---|---|---|
| Streamlit pages | Chahat | ✅ |
| Wiring orchestrator output into the UI | Both | ✅ |

## Week 9: Evaluation
**Status: ✅ Completed**

| Task | Owner | Status |
|---|---|---|
| Sentiment accuracy and embedding quality | Navneet | ✅ |
| Historical NSE backtest pilot | Chahat | ✅ |
| ADRs and end-to-end demo | Both | ✅ |

## Week 10: Polish
**Status: 🔄 Partly done**

| Task | Owner | Status |
|---|---|---|
| README with screenshots, Ollama timeout fix, failure-mode testing | Chahat | ✅ |
| Code cleanup, demo video, `v1.0` tag (moved to Week 15) | Both | ⬜ Moved to Week 15 |

## Week 11: Accounts, speed and hosting
**Status: 🔄 Partly done**

| Task | Owner | Status |
|---|---|---|
| Login, sessions, History page, parallel holdings, faster startup | Chahat | ✅ |
| 100-case backtest; seed-7 follow-up (50 of 100 run) | Navneet | 🔄 50 of 100 run |
| Database storage and hosted demo on Render + Neon (analysis still local) | Both | ✅ |

## Week 12 (30 Dec – 5 Jan): fix the base, freeze the evaluation rules
**Status: ⬜ Not started**

| Task | Owner | Done when | Status |
|---|---|---|---|
| Fix issues 1–3, 20; one shared news fetch per holding for all three news agents | Chahat | Tests added and passing | ⬜ |
| Deployment spike: pick host, hosted LLM and news provider | Chahat | One holding analysed end to end in the cloud | ⬜ |
| Daily news logger (title, description, ticker, date), started by 1 Jan | Navneet | Runs daily; terms of the source checked | ⬜ |
| Get SEntFiN 1.0 and FiQA 2018, check licences, fix splits and FiQA score-to-label mapping | Navneet | Written in the protocol; no headline shared across splits | ⬜ |
| Evaluation protocol: metrics, baselines, dev seeds, one unseen test seed | Navneet | Committed before any new experiment | ⬜ |
| Issues 16–18; finish seed-7 run (label it exploratory) | Navneet (17 test: Chahat) | Closed in OPEN_ITEMS | 🔄 Seed-7 half run |
| Confirm venue and scope with Dr. Bhatia | Both | Written decision | ⬜ |

**Scoring rule:** primary metric is flag (WEAKENING or BROKEN) vs HOLDS against DECLINE/GROWTH, reported with balanced accuracy, macro-F1 and DECLINE recall.

## Week 13 (6 – 12 Jan): data and anti-hallucination
**Status: ⬜ Not started**

| Task | Owner | Done when | Status |
|---|---|---|---|
| Thesis-verdict gold set: 150+ (thesis, evidence) cases, labelled independently | Both | Cohen's kappa reported, disagreements resolved | ⬜ |
| Relevance set: 400+ real pairs, more theses; precision/recall/F1 at threshold | Navneet | Issues 5, 6 closed | ⬜ |
| Red-flag set: 300+ real headlines, dev/test split, threshold tuned on dev only | Navneet | Issues 7, 8 closed | ⬜ |
| Entity-level triplets from SEntFiN; baselines: current sentence model, generic MiniLM, FinBERT | Navneet | Baseline table on SEntFiN dev | ⬜ |
| Self-verification: code checks every cited number against input, then one LLM critic pass | Chahat | Unsupported claims flagged and counted | ⬜ |
| Compute thresholds in code; return INSUFFICIENT_EVIDENCE when data is thin | Chahat | Issue 9 closed | ⬜ |
| `LLM_PROVIDER=api`, caching, skip LLM when no relevant news, Dockerfile | Chahat | Local and cloud both work | ⬜ |
| Fix cross-listing bleed-through | Chahat | Issue 4 closed | ⬜ |

## Week 14 (13 – 19 Jan): experiments and staging
**Status: ⬜ Not started**

| Task | Owner | Done when | Status |
|---|---|---|---|
| Error playbook built from dev-set mistakes only, then frozen | Navneet | Versioned playbook file | ⬜ |
| Experiment grid: 2 models (llama3.2 + one larger) x 4 setups (base, code facts, + verifier, + playbook) on dev data | Navneet | Results table with confidence intervals | ⬜ |
| Backtest at 500+ cases; same cases with ticker and date hidden | Navneet | Issues 10, 11 measured | ⬜ |
| FinBERT on the PhraseBank split (note: it was fine-tuned on PhraseBank, so overlap favours it); 3 training seeds for fine-tuned models | Navneet | Mean and spread reported | ⬜ |
| Train entity-level model (multi-company headlines reported separately) | Navneet | Beats or does not beat baselines on dev, recorded either way | ⬜ |
| Pass the holding's company to the sentiment tagger in Market Intelligence | Chahat | "X gains as Y struggles" tagged per company; tests pass | ⬜ |
| Parallel vs sequential agreement | Navneet | Issue 12 closed | ⬜ |
| Staging deployment, login hardening, verifier status in UI, CI running tests | Chahat | Issues 14 (staging), 15 closed | ⬜ |
| Time 8 and 12 holdings, 3 runs each, local and cloud | Chahat | Issue 13 closed | ⬜ |

## Week 15 (20 – 26 Jan): final results, deployment, paper
**Status: ⬜ Not started**

| Task | Owner | Done when | Status |
|---|---|---|---|
| Code freeze (20 Jan), then one final run on the unseen test seed and gold set | Navneet | Numbers frozen, no retuning | ⬜ |
| Test entity model once on held-out FiQA; ship it only if it helped on dev | Navneet | Cross-dataset result recorded | ⬜ |
| Final BTP report and viva slides | Both | Sent to Dr. Bhatia | ⬜ |
| Paper: data, method, experiments, results, limitations | Navneet | Draft complete | ⬜ |
| Paper: introduction, related work, system; figures | Chahat | Draft complete | ⬜ |
| Final deployment, end-to-end test on two machines, demo script, screenshots, video | Chahat | Public link works with demo user | ⬜ |
| Docstrings, README, OPEN_ITEMS, ADRs, `v1.0` tag | Both | Tag pushed | ⬜ |

## Open issues to close
| # | Issue | Source | Owner | Week | Status |
|---|---|---|---|---|---|
| 1 | Live thesis agent does not use `json_mode`; `backtest_v2` does, with a different prompt, so the backtest did not test the live path | Code review | Chahat | 12 | ⬜ |
| 2 | News filter matches only the first word of the company name ("tata", "hdfc"), letting in sister companies | Code review | Chahat | 12 | ⬜ |
| 3 | Early Warning applies no relevance filter before flagging | Code review | Chahat | 12 | ⬜ |
| 4 | Cross-listing news bleed-through (NSE vs ADR/NYSE) | OPEN_ITEMS | Chahat | 13 | ⬜ |
| 5 | 96.88% is triplet accuracy (ranking), not keep/drop accuracy at the 0.5 threshold | Code review | Navneet | 13 | ⬜ |
| 6 | Weak hard negatives (AdaniGreen, ITC, DLF) | OPEN_ITEMS | Navneet | 13 | ⬜ |
| 7 | Red-flag threshold 0.5 never tuned | OPEN_ITEMS | Navneet | 13 | ⬜ |
| 8 | Red-flag detector never checked on live news | OPEN_ITEMS | Navneet | 13 | ⬜ |
| 9 | Hallucination on sparse or missing data | OPEN_ITEMS | Chahat | 13 | ⬜ |
| 10 | HOLDS bias; seed-7 run only 50/100 | Report 8.3 | Navneet | 12–14 | 🔄 |
| 11 | Lookahead effect (ticker and date in prompt) not tested | Report 8.3 | Navneet | 14 | ⬜ |
| 12 | Parallel vs sequential verdict agreement not verified | ROADMAP | Navneet | 14 | ⬜ |
| 13 | 12 holdings never timed; 5-minute target unconfirmed | Report 9.4 | Chahat | 14 | ⬜ |
| 14 | Full analysis does not run on hosted demo | Report 9.2 | Chahat | 12–15 | 🔄 Demo hosted, analysis local only |
| 15 | Login: no rate limit or password reset; cookie not HttpOnly | Report 7.6 | Chahat | 14 | ⬜ |
| 16 | `src/db.py` (`save_run`, `load_history`) is never called: wire in or delete | Code | Navneet | 12 | ⬜ |
| 17 | `requirements.txt` version mismatches; repeat Ollama-down test on Windows | Report 10.2 | Navneet (reqs), Chahat (test) | 12 | ⬜ |
| 18 | Fine-tuned models private on Hugging Face (blocks reproduction) | README | Navneet | 12 | ⬜ |
| 19 | README and OPEN_ITEMS out of date (refresh logout, placeholder pages) | Docs | Chahat | 15 | ⬜ |
| 20 | Report shows "[?]" for three references (FinEntity, Gao et al., Look-Ahead-Bench) | Report | Chahat | 12 | ⬜ |

## Paper target
FinNLP @ ACL 2027, direct submission by 23 April 2027. Backup: RANLP 2027 (25 March or 25 May 2027).
