# Ollama-down test, 6 Dec 2026

Setup: MacBook, 8 holdings, Run Full Analysis with Ollama stopped
(SCHEDULE_RUN_ON_STARTUP=false). pgrep showed no Ollama process at the end.

Observed:
- The app did not crash; the dashboard showed "8 node error(s)" with partial results.
- Terminal: 8 thesis calls failed with "Connection refused"; all 8 theses showed N/A.
- Terminal: market summary calls failed with a warning. The Markets page showed
  "Summary unavailable" on the holdings opened (TCS, INFY); articles and sentiment still showed.
- UI only: 2 early-warning alerts showed fallback severity MEDIUM with "Severity unavailable".
- The error count in the banner matches the thesis failures only.

Note: the ITC alert ("CCI clears ITC Infotech's acquisition...") looks like a
false positive (embedding_only signal). Not investigated.
