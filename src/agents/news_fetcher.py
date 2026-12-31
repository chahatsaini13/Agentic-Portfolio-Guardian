"""
One news fetch per holding, shared by the Thesis, Market Intelligence and
Early Warning agents. Only company matching happens here; each agent still
applies its own filtering to the result.
"""

import os
import re

import requests
import yfinance as yf
from dotenv import load_dotenv

load_dotenv()

PAGE_SIZE = 50

# ticker -> other names the press uses for the company
ALIASES = {
    "TCS.NS": ["Tata Consultancy Services", "TCS"],
    "INFY.NS": ["Infosys"],
    "HDFCBANK.NS": ["HDFC Bank"],
    "ICICIBANK.NS": ["ICICI Bank"],
    "TMPV.NS": ["Tata Motors Passenger Vehicles", "Tata Motors", "TMPV"],
    "MARUTI.NS": ["Maruti Suzuki", "Maruti"],
    "HINDUNILVR.NS": ["Hindustan Unilever", "HUL"],
    "ITC.NS": ["ITC"],
    "SUNPHARMA.NS": ["Sun Pharmaceutical", "Sun Pharma"],
    "CIPLA.NS": ["Cipla"],
    "ADANIGREEN.NS": ["Adani Green Energy", "Adani Green"],
    "DLF.NS": ["DLF"],
    "RELIANCE.NS": ["Reliance Industries", "RIL"],
    "SBIN.NS": ["State Bank of India", "SBI"],
}

# A match followed by one of these words is a different company.
NOT_FOLLOWED_BY = {
    "TMPV.NS": ["Commercial", "Finance"],
    "SBIN.NS": ["Life", "Card", "Cards", "Mutual", "General", "Funds", "Securities"],
}

# Since the October 2025 demerger "Tata Motors" is the legal name of the commercial
# vehicle company, but the press still uses it for car news. For TMPV.NS the bare
# name therefore needs a passenger-vehicle word in the same text.
_BARE_NAME = {"TMPV.NS": "tata motors"}
_PASSENGER = re.compile(
    r"\b(passenger|cars?|SUVs?|JLR|Jaguar|Land Rover|Nexon|Harrier|Safari|Sierra|"
    r"Curvv|Altroz|Tiago|Tigor)\b", re.IGNORECASE)
_ELECTRIC = re.compile(r"\b(EVs?|electric)\b", re.IGNORECASE)
_COMMERCIAL = re.compile(r"\b(commercial|trucks?|bus|buses|TMCV|Iveco)\b", re.IGNORECASE)


def _about_passenger_vehicles(text: str) -> bool:
    if _PASSENGER.search(text):
        return True
    return bool(_ELECTRIC.search(text)) and not _COMMERCIAL.search(text)


_SUFFIX = re.compile(r"[\s,]+(limited|ltd|inc|plc)\.?$", re.IGNORECASE)


def company_aliases(ticker: str, company: str) -> list:
    """Full company name (without the legal suffix) plus known aliases."""
    names = [_SUFFIX.sub("", (company or "").strip())] + ALIASES.get(ticker, [])
    if not any(names):
        names = [ticker.split(".")[0]]
    return list(dict.fromkeys(n for n in names if n))


def mentions_company(text: str, ticker: str, company: str) -> bool:
    """True if the text names this company as a whole phrase. Short all-caps
    aliases (ITC, TCS) are matched case-sensitively."""
    blocked = NOT_FOLLOWED_BY.get(ticker)
    tail = rf"(?![\s-]+(?i:{'|'.join(blocked)})\b)" if blocked else ""
    for name in company_aliases(ticker, company):
        if name.lower() == _BARE_NAME.get(ticker) and not _about_passenger_vehicles(text):
            continue
        flags = 0 if name.isupper() and len(name) <= 4 else re.IGNORECASE
        if re.search(rf"(?<!\w){re.escape(name)}(?!\w){tail}", text, flags):
            return True
    return False


def fetch_company_name(ticker: str) -> str:
    """yfinance long/short name, or the bare ticker if the lookup fails."""
    try:
        info = yf.Ticker(ticker).info
        return info.get("longName") or info.get("shortName") or ticker.split(".")[0]
    except Exception as e:
        print(f"[warn] could not fetch company name for {ticker}: {e}")
        return ticker.split(".")[0]


def fetch_company_news(ticker: str, company: str, page_size: int = PAGE_SIZE) -> list:
    """Latest articles that name the company, newest first."""
    api_key = os.environ.get("NEWSAPI_KEY")
    if not api_key:
        print("[warn] NEWSAPI_KEY not set - skipping news.")
        return []

    resp = requests.get(
        "https://newsapi.org/v2/everything",
        params={
            "q": " OR ".join(f'"{n}"' for n in company_aliases(ticker, company)),
            "searchIn": "title,description",
            "language": "en",
            "sortBy": "publishedAt",
            "pageSize": page_size,
            "apiKey": api_key,
        },
        timeout=20,
    )
    if resp.status_code != 200:
        print(f"[warn] NewsAPI returned {resp.status_code}: {resp.text[:200]}")
        return []

    return [
        {
            "title": a.get("title"),
            "description": a.get("description"),
            "source": (a.get("source") or {}).get("name"),
            "published_at": a.get("publishedAt"),
        }
        for a in resp.json().get("articles", [])
        if mentions_company(f"{a.get('title') or ''} {a.get('description') or ''}", ticker, company)
    ]


def get_holding_news(ticker: str) -> dict:
    company = fetch_company_name(ticker)
    return {"company": company, "articles": fetch_company_news(ticker, company)}
