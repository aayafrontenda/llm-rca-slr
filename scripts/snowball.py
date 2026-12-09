"""Funnel step 7: one iteration of backward + forward snowballing (Wohlin 2014) from the seed studies, via Semantic Scholar.
(OpenAlex now needs a per-user API key for paging; Semantic Scholar works unauthenticated with backoff.)

Usage: <venv>/bin/python -I scripts/snowball.py          (needs certifi)
Backward = works each seed cites; forward = works citing each seed. Window: publication year 2022-2026 (as the search).
Candidates already in our records (DOI, arXiv id or normalised title) are dropped as duplicates.
Writes: data/processed/snowball/seeds.json        (resolved seeds, for the methods section)
        data/processed/snowball/candidates.csv    (new records to screen on title/abstract, same criteria v2)
        data/processed/snowball/counts.json       (retrieved / duplicates / new, for PRISMA "other sources")
"""
import csv
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

import certifi

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
OUT = PROC / "snowball"
CTX = ssl.create_default_context(cafile=certifi.where())
UA = {"User-Agent": "slr-snowballing/1.0 (academic systematic review)"}
API = "https://api.semanticscholar.org/graph/v1/paper/"
FIELDS = "paperId,title,abstract,year,venue,externalIds,publicationTypes"
YEARS = (2022, 2026)

SEEDS = [  # (short name, title used to resolve the seed)
    ("RCACopilot", "Automatic Root Cause Analysis via Large Language Models for Cloud Incidents"),
    ("RCAgent", "RCAgent: Cloud Root Cause Analysis by Autonomous Agents with Tool-Augmented Large Language Models"),
    ("mABC", "mABC: Multi-Agent Blockchain-Inspired Collaboration for Root Cause Analysis in Micro-Services Architecture"),
    ("Flow-of-Action", "Flow-of-Action: SOP Enhanced LLM-Based Multi-Agent System for Root Cause Analysis"),
    ("OpenRCA", "OpenRCA: Can Large Language Models Locate the Root Cause of Software Failures?"),
    ("RCAEval", "RCAEval: A Benchmark for Root Cause Analysis of Microservice Systems with Telemetry Data"),
    ("AIOpsLab", "AIOpsLab: A Holistic Framework to Evaluate AI Agents for Enabling Autonomous Clouds"),
    ("AIOps-LLM survey", "A Survey of AIOps in the Era of Large Language Models"),
]


def get(path, params):
    url = API + path + "?" + urllib.parse.urlencode(params)
    for attempt in range(10):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60, context=CTX) as r:
                time.sleep(1.5)  # unauthenticated shared rate limit
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("Semantic Scholar keeps rate-limiting: " + url)


def norm(t):
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


def row(w, via):
    ids = w.get("externalIds") or {}
    return {"s2_id": w.get("paperId") or "", "title": w.get("title") or "", "year": w.get("year") or "",
            "venue": w.get("venue") or "", "doi": ids.get("DOI") or "", "arxiv_id": ids.get("ArXiv") or "",
            "type": ",".join(w.get("publicationTypes") or []), "abstract": w.get("abstract") or "", "via": via}


def linked(pid, kind):
    """kind = 'references' (backward) or 'citations' (forward); returns paper dicts."""
    key = "citedPaper" if kind == "references" else "citingPaper"
    out, off = [], 0
    while True:
        page = get(f"{pid}/{kind}", {"fields": FIELDS, "limit": 1000, "offset": off})
        out += [d[key] for d in page.get("data") or [] if d.get(key) and d[key].get("paperId")]
        if "next" not in page or not page.get("data"):
            return out
        off = page["next"]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    known_doi, known_arx, known_t = set(), set(), set()
    for r in csv.DictReader((PROC / "records_merged.csv").open(encoding="utf-8")):
        if r["doi"]:
            known_doi.add(r["doi"].lower())
        if r["arxiv_id"]:
            known_arx.add(re.sub(r"v\d+$", "", r["arxiv_id"]))
        known_t.add(norm(r["title"]))

    seeds, cands = [], {}
    for name, title in SEEDS:
        w = get("search/match", {"query": title, "fields": "paperId,title,year,citationCount,referenceCount"})["data"][0]
        score = round(SequenceMatcher(None, norm(w["title"]), norm(title)).ratio(), 2)
        back, fwd = linked(w["paperId"], "references"), linked(w["paperId"], "citations")
        seeds.append({"seed": name, "s2_id": w["paperId"], "title": w["title"], "match": score, "year": w.get("year"),
                      "references": len(back), "citations": len(fwd)})
        print(f"seed {name:18} -> {w['title'][:70]!r} (match {score}, refs {len(back)}, cited_by {len(fwd)})", flush=True)
        for x, d in [(x, "backward") for x in back] + [(x, "forward") for x in fwd]:
            cands.setdefault(x["paperId"], (x, set()))[1].add(f"{name}:{d}")

    seed_ids = {s["s2_id"] for s in seeds}
    stats = {"retrieved": len(cands), "out_of_window": 0, "is_seed": 0, "already_in_records": 0, "new": 0}
    rows = []
    for x, via in cands.values():
        r = row(x, ";".join(sorted(via)))
        if r["s2_id"] in seed_ids:
            stats["is_seed"] += 1
        elif not (r["year"] and YEARS[0] <= int(r["year"]) <= YEARS[1]):
            stats["out_of_window"] += 1
        elif (r["doi"].lower() in known_doi or (r["arxiv_id"] and r["arxiv_id"] in known_arx)
              or norm(r["title"]) in known_t):
            stats["already_in_records"] += 1
        else:
            stats["new"] += 1
            rows.append(r)
    (OUT / "seeds.json").write_text(json.dumps(seeds, indent=2), encoding="utf-8")
    (OUT / "counts.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    with (OUT / "candidates.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else ["s2_id"])
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["title"]))
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
