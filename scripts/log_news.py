"""Daily news logger: title, description, ticker, date. Appends only new items.

    python scripts/log_news.py                 # tickers from data/theses.json
    python scripts/log_news.py --tickers TCS.NS INFY.NS

The log stays local (data/news_log/ is git-ignored). See docs/data/news_logger.md
for the NewsAPI terms and for scheduling.
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
from src.agents.news_fetcher import ALIASES, fetch_company_news  # also loads .env

DEFAULT_LOG = os.path.join(ROOT, "data", "news_log", "news.jsonl")


def key(ticker, title):
    return ticker, re.sub(r"\W+", " ", title or "").strip().lower()


def append_new(path, ticker, articles):
    seen = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    seen.add(key(r["ticker"], r["title"]))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    added = 0
    with open(path, "a", encoding="utf-8") as f:
        for a in articles:
            k = key(ticker, a.get("title"))
            if not k[1] or k[1] == "removed" or k in seen:
                continue
            seen.add(k)
            f.write(json.dumps({"title": a["title"], "description": a.get("description") or "",
                                "ticker": ticker, "date": (a.get("published_at") or "")[:10]},
                               ensure_ascii=False) + "\n")
            added += 1
    return added


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--tickers", nargs="+")
    ap.add_argument("--log-path", default=DEFAULT_LOG)
    a = ap.parse_args(argv)
    if not os.environ.get("NEWSAPI_KEY"):
        raise SystemExit("NEWSAPI_KEY is not set (put it in .env).")
    tickers = a.tickers
    if not tickers:
        with open(os.path.join(ROOT, "data", "theses.json"), encoding="utf-8") as f:
            tickers = list(json.load(f))
    fetched = added = 0
    for t in tickers:
        company = ALIASES.get(t, [t.split(".")[0]])[0]
        try:
            articles = fetch_company_news(t, company)
        except Exception as e:
            print(f"[warn] {t}: {type(e).__name__}")
            continue
        n = append_new(a.log_path, t, articles)
        fetched += len(articles)
        added += n
        print(f"{t}: {len(articles)} fetched, {n} new")
    print(f"total: {fetched} fetched, {added} new")
    if not fetched:
        raise SystemExit("Nothing fetched for any ticker: check the key, quota and network.")


if __name__ == "__main__":
    main()
