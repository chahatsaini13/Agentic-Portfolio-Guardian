import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
from log_news import append_new


def test_duplicates_are_skipped(tmp_path):
    path = str(tmp_path / "news.jsonl")
    item = {"title": "TCS wins deal", "description": None, "published_at": "2027-01-01T10:00:00Z"}
    again = dict(item, title="TCS wins deal!")
    assert append_new(path, "TCS.NS", [item, again, {"title": "[Removed]"}]) == 1
    assert append_new(path, "TCS.NS", [item]) == 0
    assert append_new(path, "INFY.NS", [item]) == 1
    row = json.loads(open(path, encoding="utf-8").readline())
    assert row == {"title": "TCS wins deal", "description": "", "ticker": "TCS.NS", "date": "2027-01-01"}
