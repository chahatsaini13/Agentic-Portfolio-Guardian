# Notes for the final BTP report

The end-semester report already submitted is not changed. Apply these when writing the final one.

## Missing references (issue 20)
- `finentity`: Tang, Yang, Huang, Tam, Tang. "FinEntity: Entity-level Sentiment Classification
  for Financial Texts." EMNLP 2023, pp. 15465-15471. https://aclanthology.org/2023.emnlp-main.956/
- `gao`: Gao, Jiang, Yan. "Detecting Lookahead Bias in LLM Forecasts." arXiv:2512.23847,
  2025 (revised June 2026).
- `lab`: Benhenda. "Look-Ahead-Bench: a Standardized Benchmark of Look-ahead Bias in
  Point-in-Time LLMs for Finance." arXiv:2601.13770, 2026.

## Changes to describe
- 66 automated tests (31 Dec 2026). Re-count before writing.
- News is fetched once per holding by company name and aliases; thesis keywords are no longer
  in the query.
- `backtest_v2` used its own prompt, so it did not test the live Thesis Agent prompt.
- One holding ran in GitHub Codespaces with a hosted LLM; the full analysis still does not run
  on the public host (see `docs/deployment/week12_spike.md`).
- News filtering kept no articles in that run, and the output wrongly implied there was no news.
- The Ollama-down test has now been run on Windows as well as macOS.
