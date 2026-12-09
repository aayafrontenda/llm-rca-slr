"""Funnel step 4: merge Claude's title/abstract screening batches, validate them, update PRISMA counts.

Usage: python3 scripts/merge_screening.py
Reads : data/processed/records_screen.csv, data/processed/batches/batch_*_out.jsonl
Writes: data/processed/screen_llm.csv (one row per record: metadata + decision, code, domain, reason)
        data/processed/prisma_counts.json (adds the "title_abstract_screening" block)
"""
import csv
import json
from collections import Counter
from pathlib import Path

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "processed"
DECISIONS = {"INCLUDE", "EXCLUDE", "UNSURE"}
CODES = {"IC", "", "EC1", "EC2", "EC3", "EC4", "EC5", "EC6", "EC7", "SECONDARY"}
DOMAINS = {"MS", "CLOUD", "GPU", "PIPE", "DB", "-"}


def main():
    records = {r["record_id"]: r for r in csv.DictReader((OUT / "records_screen.csv").open())}
    decisions, problems = {}, []
    for f in sorted((OUT / "batches").glob("batch_*_out.jsonl")):
        for n, line in enumerate(f.read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError as e:
                problems.append(f"{f.name}:{n} bad JSON: {e}")
                continue
            rid = d.get("record_id")
            if rid not in records:
                problems.append(f"{f.name}:{n} unknown record_id {rid}")
            elif rid in decisions:
                problems.append(f"{f.name}:{n} duplicate decision for {rid}")
            if d.get("decision") not in DECISIONS or d.get("code") not in CODES or d.get("domain") not in DOMAINS:
                problems.append(f"{f.name}:{n} invalid value(s) {d}")
            if d.get("decision") == "INCLUDE" and d.get("code") != "IC":
                problems.append(f"{f.name}:{n} INCLUDE without code IC")
            if d.get("decision") == "EXCLUDE" and d.get("code") in ("IC", ""):
                problems.append(f"{f.name}:{n} EXCLUDE without an exclusion code")
            decisions[rid] = d

    missing = [rid for rid in records if rid not in decisions]
    print(f"records: {len(records)}  decided: {len(decisions)}  missing: {len(missing)}  problems: {len(problems)}")
    for p in problems[:20]:
        print("  !", p)
    for m in missing[:20]:
        print("  missing:", m)

    rows = []
    for rid, r in records.items():
        d = decisions.get(rid, {})
        rows.append({"record_id": rid, "title": r["title"], "year": r["year"], "venue": r["venue"],
                     "doi": r["doi"], "arxiv_id": r["arxiv_id"], "found_in": r["found_in"],
                     "decision": d.get("decision", ""), "code": d.get("code", ""),
                     "domain": d.get("domain", ""), "reason": d.get("reason", "")})
    with (OUT / "screen_llm.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    dec = Counter(r["decision"] for r in rows if r["decision"])
    codes = Counter(r["code"] for r in rows if r["decision"] == "EXCLUDE")
    dom = Counter(r["domain"] for r in rows if r["decision"] in ("INCLUDE", "UNSURE"))
    block = {"screened": sum(dec.values()), "decisions": dict(dec), "exclusion_codes": dict(codes),
             "to_full_text": dec.get("INCLUDE", 0) + dec.get("UNSURE", 0),
             "domains_of_kept": dict(dom), "missing": len(missing)}
    path = OUT / "prisma_counts.json"
    counts = json.loads(path.read_text()) if path.exists() else {}
    counts["title_abstract_screening"] = block
    path.write_text(json.dumps(counts, indent=2, ensure_ascii=False))
    print(json.dumps(block, indent=2))


if __name__ == "__main__":
    main()
