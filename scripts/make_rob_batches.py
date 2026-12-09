"""Batches for the risk-of-bias pass (protocol/risk_of_bias.md), one model reader per batch.

Usage: python3 scripts/make_rob_batches.py
Reads : data/processed/extraction.csv                       included studies (task, paradigm, metrics, datasets)
        data/processed/recode/evaluation_setting_final.csv  adjudicated evaluation setting (domain D1)
        data/fulltext/txt/<record_id>.txt                   full texts (local only, never published)
Writes: data/fulltext/txt_noref/<record_id>.txt             full text without the reference list (local only)
        data/processed/rob/rob_batch_NN.json                15 studies per batch, in a fixed random order
D1 is not judged by the model: it comes from the adjudicated evaluation setting (make_rob_table.py).
"""
import csv
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
TXT = ROOT / "data" / "fulltext" / "txt"
NOREF = ROOT / "data" / "fulltext" / "txt_noref"
OUT = PROC / "rob"
SIZE = 15
REF_HEAD = re.compile(r"^\s*(?:\d+\.?\s*|[IVX]+\.\s*)?(references|bibliography|literature cited)\s*$", re.I | re.M)


def strip_refs(text):
    """Cut at the last 'References' heading in the second half of the text (appendices after it are kept out too)."""
    heads = [m.start() for m in REF_HEAD.finditer(text) if m.start() > len(text) * 0.5]
    return (text[:heads[-1]], True) if heads else (text, False)


def main():
    es = {r["record_id"]: r for r in csv.DictReader((PROC / "recode" / "evaluation_setting_final.csv").open(encoding="utf-8"))}
    rows = [r for r in csv.DictReader((PROC / "extraction.csv").open(encoding="utf-8")) if r["ft_decision"] == "INCLUDE"]
    NOREF.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    items, cut = [], 0
    for r in rows:
        name = re.sub(r"[:/]", "_", r["record_id"]) + ".txt"
        text, was_cut = strip_refs((TXT / name).read_text(encoding="utf-8", errors="ignore"))
        cut += was_cut
        (NOREF / name).write_text(text, encoding="utf-8")
        items.append({"record_id": r["record_id"], "title": r["title"], "txt": f"data/fulltext/txt_noref/{name}",
                      "chars": len(text), "task": r["task"], "paradigm": r["paradigm"],
                      "eval_setting": es[r["record_id"]]["settings"], "datasets": r["datasets"], "metrics": r["metrics"]})
    random.Random(591).shuffle(items)  # mixes years and sources across batches
    n = (len(items) + SIZE - 1) // SIZE
    for i in range(n):
        (OUT / f"rob_batch_{i + 1:02d}.json").write_text(json.dumps(items[i::n], indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"{len(items)} studies, {cut} reference lists cut, {n} batches -> {OUT}; "
          f"{sum(x['chars'] for x in items) / 1e6:.1f}M chars in all")


if __name__ == "__main__":
    main()
