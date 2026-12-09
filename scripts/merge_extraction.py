"""Funnel step 6c: merge full-text eligibility + extraction batches into one table and validate it.

Usage: python3 scripts/merge_extraction.py
Reads : data/processed/extraction/*_out.jsonl (database search) and data/processed/snowball/extraction/*_out.jsonl
        (citation searching and preprint repositories, ids "s2:" and "other:"); then every zz_*.jsonl patch, the authors'
        adjudication (zz_adjudication.jsonl) last. A zz_ file only updates the fields it gives.
        data/processed/recode/evaluation_setting_final.csv (evaluation setting, see protocol/evaluation_setting.md)
Writes: data/processed/extraction.csv (with columns source, eval_settings, eval_primary), and the
        "full_text_progress" block of prisma_counts.json
"""
import csv
import json
from collections import Counter
from pathlib import Path

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
FIELDS = ["record_id", "ft_decision", "ft_code", "domain", "task", "paradigm", "multi_agent", "modalities",
          "knowledge", "llms", "datasets", "production", "metrics", "headline_result", "artefacts", "qac", "notes"]


def main():
    rows, problems = {}, []
    dirs = (PROC / "extraction", PROC / "snowball" / "extraction")
    last = ("zz_adjudication.jsonl", "zz_rules_round2.jsonl")  # authors' decisions, then the written rules applied after them
    patches = [f for d in dirs for f in sorted(d.glob("zz_*.jsonl")) if f.name not in last]
    files = [f for d in dirs for f in sorted(d.glob("*_out.jsonl"))] + patches + [PROC / "extraction" / n for n in last]
    for f in [f for f in files if f.exists()]:
        for n, line in enumerate(f.read_text().splitlines(), 1):
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError as e:
                problems.append(f"{f.name}:{n} {e}")
                continue
            if f.name.startswith("zz_") and d.get("record_id") in rows:  # partial fix-up: update fields only
                rows[d["record_id"]].update({k: v for k, v in d.items() if v not in ("", None)})
                continue
            if d.get("ft_decision") == "INCLUDE":
                q = d.get("qac")
                if not (isinstance(q, list) and len(q) == 6):
                    problems.append(f"{f.name}:{n} qac not six values for {d.get('record_id')}")
            else:
                d["qac"] = []
            rows[d["record_id"]] = d
    screen = {r["record_id"]: r for r in csv.DictReader((PROC / "screen_llm.csv").open())}
    screen.update({r["record_id"]: r for r in csv.DictReader((PROC / "snowball" / "screen_snowball.csv").open())})
    for r in csv.DictReader((ROOT / "data" / "raw" / "other" / "scopus_preprints_nonarxiv_title_screen.csv").open()):
        screen[f"other:n{r['n']}"] = {"title": r["title"], "year": r["year"], "venue": f"{r['repository']} (preprint)"}
    retr = {r["record_id"]: r for r in csv.DictReader((PROC / "fulltext_retrieval.csv").open())}
    es_path = PROC / "recode" / "evaluation_setting_final.csv"
    es = {r["record_id"]: r for r in csv.DictReader(es_path.open())} if es_path.exists() else {}
    source = lambda rid: "preprint" if rid.startswith("other:") else "citation" if rid.startswith("s2:") else "databases"
    with (PROC / "extraction.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["title", "year", "venue", "source"] + FIELDS + ["eval_settings", "eval_primary"])
        w.writeheader()
        for rid, d in rows.items():
            s = screen.get(rid, {})
            out = {k: (json.dumps(d.get(k)) if k == "qac" else d.get(k, "")) for k in FIELDS}
            e = es.get(rid, {})
            w.writerow({"title": s.get("title", ""), "year": s.get("year", ""), "venue": s.get("venue", ""), "source": source(rid),
                        **out, "eval_settings": e.get("settings", ""), "eval_primary": e.get("primary", "")})

    inc = [d for d in rows.values() if d.get("ft_decision") == "INCLUDE"]
    exc = [d for d in rows.values() if d.get("ft_decision") != "INCLUDE"]
    missing_result = [d["record_id"] for d in inc if "not stated" in str(d.get("headline_result", "")).lower()]
    ft = {"retrieved": sum(r["status"] == "ok" for r in retr.values()),
          "not_retrieved_yet": sum(r["status"] != "ok" for r in retr.values()),
          "assessed": len(rows), "included_so_far": len(inc),
          "excluded_so_far": len(exc), "excluded_codes": dict(Counter(d.get("ft_code") for d in exc)),
          "included_without_result": len(missing_result)}
    path = PROC / "prisma_counts.json"
    c = json.loads(path.read_text())
    c["full_text_progress"] = ft
    # PRISMA full-text boxes, one per branch. Databases: records kept at title/abstract screening (313 sought).
    # Other methods: citation searching (snowball) + preprint repositories ("other:"), sought separately.
    def branch(srcs):
        rs = [d for rid, d in rows.items() if src(rid) in srcs]
        exc = [d for d in rs if d.get("ft_decision") != "INCLUDE"]
        return {"assessed": len(rs), "excluded": len(exc), "included": len(rs) - len(exc),
                "excluded_codes": dict(Counter(d.get("ft_code") for d in exc))}
    src = lambda rid: "preprint" if rid.startswith("other:") else "citation" if rid.startswith("s2:") else "databases"
    snow_log = list(csv.DictReader((PROC / "snowball" / "fulltext_retrieval_snowball.csv").open()))
    other_log = list(csv.DictReader((PROC / "snowball" / "fulltext_retrieval_other.csv").open()))
    db = branch({"databases"})
    om = branch({"citation", "preprint"})
    db.update({"sought": len(retr), "not_retrieved": sum(r["status"] != "ok" for r in retr.values())})
    om.update({"sought": len(snow_log) + len(other_log),
               "not_retrieved": sum(r["status"] != "ok" for r in snow_log + other_log),
               "included_citation": branch({"citation"})["included"], "included_preprint": branch({"preprint"})["included"]})
    c["full_text"] = {**db, "snowball": om["included"], "included_databases": db["included"],
                      "included": db["included"] + om["included"]}
    c["other_methods_fulltext"] = om
    path.write_text(json.dumps(c, indent=2, ensure_ascii=False))
    print(json.dumps(ft, indent=2))
    print("by task:", dict(Counter(d.get("task") for d in inc)))
    print("by paradigm:", dict(Counter(d.get("paradigm") for d in inc)))
    print("by domain:", dict(Counter(d.get("domain") for d in inc)))
    for p in problems[:15]:
        print("  !", p)
    (PROC / "missing_results.txt").write_text("\n".join(missing_result))


if __name__ == "__main__":
    main()
