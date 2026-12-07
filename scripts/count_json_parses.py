import json, os, sys, time
os.environ.setdefault("USE_TF", "0")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from src.agents import market_intelligence_agent as mia, early_warning_agent as ewa
from src.llm_client import call_llm

label = sys.argv[1]
articles = [
 ("TCS.NS","Tata Consultancy Services","TCS wins large cloud deal from European bank","Deal worth several hundred million dollars over five years."),
 ("INFY.NS","Infosys","Infosys cuts FY revenue guidance amid weak client spending","Shares fell after management lowered the outlook."),
 ("HDFCBANK.NS","HDFC Bank","HDFC Bank CFO resigns unexpectedly","Board has started a search for a successor."),
 ("ITC.NS","ITC","CCI clears ITC Infotech acquisition","Regulator approved the deal without conditions."),
 ("ICICIBANK.NS","ICICI Bank","ICICI Bank faces penalty over compliance lapses","Regulator imposed a fine for non-compliance."),
 ("RELIANCE.NS","Reliance Industries","Reliance retail arm posts record quarterly profit","Revenue grew strongly year on year."),
 ("DLF.NS","DLF","DLF sued over delayed housing project","Buyers filed a lawsuit alleging delays."),
 ("ADANIGREEN.NS","Adani Green","Adani Green credit rating downgraded by agency","Agency cited high leverage."),
 ("SBIN.NS","State Bank of India","SBI announces new savings account scheme","Scheme targets young customers."),
 ("WIPRO.NS","Wipro","Wipro CEO steps down after five years","Company named an interim chief."),
 ("LT.NS","Larsen and Toubro","L&T bags orders worth thousands of crores","Orders span infrastructure and energy."),
 ("TATAMOTORS.NS","Tata Motors","Tata Motors recalls vehicles over safety fault","Investigation into the defect is ongoing."),
]
res = {"market": 0, "severity": 0}
for tk, co, title, desc in articles:
    art = {"title": title, "description": desc, "source": "test", "published_at": "2026-12-01", "flag_type": "test", "sentiment": "neutral"}
    for kind, prompt in (("market", mia.build_prompt(tk, co, [art])), ("severity", ewa.build_severity_prompt(tk, co, art))):
        raw = mia.call_ollama(prompt) if kind == "market" else ewa.call_ollama(prompt)
        key = "summary" if kind == "market" else "severity"
        try:
            ok = key in json.loads(raw.strip())
        except Exception:
            ok = False
        res[kind] += ok
        print(label, tk, kind, "clean" if ok else "NOT clean", flush=True)
print(label, "RESULT clean parses: market", res["market"], "/", len(articles), "severity", res["severity"], "/", len(articles))
