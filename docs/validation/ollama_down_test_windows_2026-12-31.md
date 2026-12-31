# Ollama-down test on Windows, 31 Dec 2026

Setup: Windows laptop, 8 holdings, Ollama stopped. Run once from the command line
(`python -m src.orchestrator`) and once from the dashboard (Run Full Analysis,
SCHEDULE_RUN_ON_STARTUP=false).

Command line (full log: `ollama_down_windows_log.txt`):
- The run finished with 8 errors, one thesis "could not reach Ollama" failure per holding.
  All 8 `thesis_status` values are null.
- All 8 market summaries show "Summary unavailable".
- 7 early-warning alerts show fallback severity MEDIUM with "Severity unavailable".
- As on macOS, the error count covers the thesis failures only.

Dashboard (observed by hand):
- The app did not crash. The banner showed "8 node error(s)" with partial results.
- Markets page, TCS: "Summary unavailable", with the article and its sentiment still shown.

Not recorded from the dashboard: thesis cards, early-warning cards, other holdings.
