"""Build SEntFiN train/dev/test splits and map FiQA 2018 Task 1 scores to labels.

Get the data (not committed):
  git clone https://github.com/pyRis/SEntFiN data/external/SEntFiN          (MIT)
  FiQA Task 1 JSON files from the organisers: https://sites.google.com/view/fiqa/home

    python scripts/prepare_sentiment_data.py
    python scripts/prepare_sentiment_data.py --fiqa data/external/fiqa/*.json

SEntFiN headlines are grouped by a normalised key (case, punctuation and numbers
ignored) and a whole group goes to one split. With --fiqa, groups that also occur
in FiQA are dropped from SEntFiN, and FiQA is written as a test file only.
"""
import argparse
import ast
import csv
import hashlib
import json
import os
import re

NEUTRAL_BAND = 0.1
SPLITS = (("train", 0.70), ("dev", 0.85), ("test", 1.0))


def headline_key(text):
    t = re.sub(r"\d+(?:[.,]\d+)*", "0", (text or "").lower())
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def split_of(key):
    """Stable split from a hash of the key, independent of row order."""
    x = int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) / 2**32
    return next(name for name, upper in SPLITS if x < upper)


def fiqa_label(score, band=NEUTRAL_BAND):
    """[-1, -band) negative, [-band, band) neutral, [band, 1] positive."""
    s = float(score)
    if not -1 <= s <= 1:
        raise ValueError(f"FiQA score out of range: {s}")
    return "negative" if s < -band else "positive" if s >= band else "neutral"


def load_sentfin(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            try:
                entities = ast.literal_eval(row["Decisions"])
            except (ValueError, SyntaxError):
                print(f"[warn] unreadable labels, row {row['S No.']} skipped")
                continue
            yield {"id": row["S No."], "headline": row["Title"].strip(), "entities": entities}


def load_fiqa(paths):
    for p in paths:
        with open(p, encoding="utf-8") as f:
            data = json.load(f)
        for i, item in (data.items() if isinstance(data, dict) else enumerate(data)):
            for info in item["info"]:
                score = float(info["sentiment_score"])
                yield {"id": f"{os.path.basename(p)}:{i}", "sentence": item["sentence"],
                       "target": info.get("target"), "score": score, "label": fiqa_label(score),
                       "label_sign_only": fiqa_label(score, band=1e-9)}


def write(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--sentfin", default="data/external/SEntFiN/SEntFiN.csv")
    ap.add_argument("--fiqa", nargs="*", default=[])
    ap.add_argument("--out", default="data/splits")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    fiqa = list(load_fiqa(a.fiqa))
    fiqa_keys = {headline_key(r["sentence"]) for r in fiqa}
    splits, dropped = {name: [] for name, _ in SPLITS}, 0
    for r in load_sentfin(a.sentfin):
        k = headline_key(r["headline"])
        if k in fiqa_keys:
            dropped += 1
            continue
        splits[split_of(k)].append(r)
    keys = {n: {headline_key(r["headline"]) for r in rows} for n, rows in splits.items()}
    assert not (keys["train"] & keys["dev"] or keys["train"] & keys["test"] or keys["dev"] & keys["test"])
    for name, rows in splits.items():
        write(os.path.join(a.out, f"sentfin_{name}.jsonl"), rows)
        print(f"sentfin {name}: {len(rows)} headlines")
    print(f"dropped because also in FiQA: {dropped}")
    if fiqa:
        write(os.path.join(a.out, "fiqa_test.jsonl"), fiqa)
        print(f"fiqa test: {len(fiqa)} target labels")


if __name__ == "__main__":
    main()
