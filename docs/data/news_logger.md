# Daily news logger

`python scripts/log_news.py` appends new headlines to `data/news_log/news.jsonl`
(fields: title, description, ticker, date). Duplicates (same ticker, same title
ignoring case and punctuation) are skipped, so re-running is safe.

## NewsAPI terms (https://newsapi.org/terms, dated 30 April 2020, read 1 Jan 2027)
- The free Developer plan is for development and testing in a development
  environment only, not staging or production (including internally).
- No clause found that explicitly allows or forbids storing the returned data,
  or that requires deleting it.
- Data may not be publicly released without authorisation; third-party content
  keeps its own copyright; building a competing news database is not allowed.

Our rule: keep the log on your own machine, never commit or publish it.
Open point: ask NewsAPI in writing whether a daily research log is allowed on the
Developer plan. This is a reading of the terms, not legal advice.

## Scheduling (once a day)
Replace `REPO` with the full path of the repository.

Linux / macOS (`crontab -e`, 21:00 daily):

    0 21 * * * cd REPO && .venv/bin/python scripts/log_news.py >> news_log.txt 2>&1

Windows (Command Prompt):

    schtasks /create /tn PortfolioNewsLog /sc daily /st 21:00 /tr "cmd /c cd /d REPO && .venv\Scripts\python scripts\log_news.py >> news_log.txt 2>&1"

The job only runs while the computer is on. The Developer plan delays articles
by about 24 hours and searches about one month back.
