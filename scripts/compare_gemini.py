"""Dual extraction: compare Claude's full-text extraction with Gemini's independent one.

Usage: python3 scripts/compare_gemini.py [path/to/gemini_extraction.jsonl]
       (default: ../gemini-extraction/output/gemini_extraction.jsonl)
Reads : data/processed/extraction.csv (Claude, after merge_extraction.py)
Writes: data/processed/dual_extraction/agreement.json   (Po, Cohen's kappa, Gwet's AC1 on INCLUDE/EXCLUDE;
                                                          per-field agreement on studies both include)
        data/processed/dual_extraction/to_adjudicate.csv (every disagreement, for the two human authors:
                                                          fill column `final` and `by`)
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
GEM = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT.parent / "gemini-extraction" / "output" / "gemini_extraction.jsonl"
EXACT = ["domain", "task", "paradigm", "multi_agent", "production", "artefacts"]
SETS = ["modalities", "knowledge"]


def kappa_ac1(pairs):
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    ca, cb = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    cats = set(ca) | set(cb)
    pe = sum(ca[c] / n * cb[c] / n for c in cats)
    pi = {c: (ca[c] + cb[c]) / (2 * n) for c in cats}
    pe_g = sum(p * (1 - p) for p in pi.values()) / max(1, len(cats) - 1)
    return round(po, 3), round((po - pe) / (1 - pe), 3) if pe < 1 else 1.0, round((po - pe_g) / (1 - pe_g), 3)


def as_set(v):
    v = (v or "").upper().replace(" ", "")
    return frozenset(x for x in v.split(",") if x and x not in ("-", "NONE", "NOTSTATED"))


def claude_view():
    """Claude's own extraction: batch outputs + Claude's DUP/result fixes, WITHOUT the authors' adjudication patch
    (zz_adjudication.jsonl), so that agreement is measured between the two extractors, not against the final values."""
    titles = {r["record_id"]: r["title"] for r in csv.DictReader((PROC / "extraction.csv").open())}
    # records from citation searching and preprint repositories (round 2) are extracted under data/processed/snowball/
    for p in (PROC / "snowball" / "fulltext_retrieval_snowball.csv", PROC / "snowball" / "fulltext_retrieval_other.csv"):
        if p.exists():
            titles.update({r["record_id"]: r["title"] for r in csv.DictReader(p.open(encoding="utf-8"))})
    rows = {}
    files = []
    for d in (PROC / "extraction", PROC / "snowball" / "extraction"):  # main corpus first, then other methods
        files += sorted(d.glob("*_out.jsonl")) + \
            [f for f in sorted(d.glob("zz_*.jsonl")) if f.name != "zz_adjudication.jsonl"]
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                d = json.loads(line)
                if f.name.startswith("zz_") and d["record_id"] in rows:
                    rows[d["record_id"]].update({k: v for k, v in d.items() if v not in ("", None)})
                else:
                    rows[d["record_id"]] = d
    for k, d in rows.items():
        d["title"] = titles.get(k, "")
        for key in ("ft_code", "notes", *EXACT, *SETS):
            d[key] = str(d.get(key, "") or "")
    return rows


def main():
    cl = claude_view()
    gm = {}
    for line in GEM.read_text(encoding="utf-8").splitlines():
        if line.strip():
            g = json.loads(line)
            gm[g["record_id"]] = g
    both = [k for k in gm if k in cl and gm[k]["ft_decision"] in ("INCLUDE", "EXCLUDE")]
    errors = [k for k in gm if gm[k]["ft_decision"] not in ("INCLUDE", "EXCLUDE")]
    unknown = [k for k in gm if k not in cl]
    pairs = [(cl[k]["ft_decision"], gm[k]["ft_decision"]) for k in both]
    po, k, ac1 = kappa_ac1(pairs)
    res = {"compared": len(both), "gemini_errors": len(errors), "gemini_unknown_ids": unknown,
           "decision": {"po": po, "kappa": k, "ac1": ac1, "confusion_claude_x_gemini": Counter(f"{a}/{b}" for a, b in pairs)},
           "fields_on_both_include": {}, "decision_by_source": {}}
    src = lambda x: "other_methods" if x.startswith(("s2:", "other:")) else "databases"
    for s in ("databases", "other_methods"):
        sp = [(cl[k]["ft_decision"], gm[k]["ft_decision"]) for k in both if src(k) == s]
        if sp:
            spo, sk, sac1 = kappa_ac1(sp)
            res["decision_by_source"][s] = {"n": len(sp), "po": spo, "kappa": sk, "ac1": sac1}
    adj = [{"record_id": x, "title": cl[x]["title"], "field": "ft_decision",
            "claude": f"{cl[x]['ft_decision']} {cl[x]['ft_code']}", "gemini": f"{gm[x]['ft_decision']} {gm[x].get('ft_code', '')}",
            "claude_notes": cl[x]["notes"], "gemini_notes": f"{gm[x].get('notes', '')} | {gm[x].get('evidence', '')}"}
           for x in both if cl[x]["ft_decision"] != gm[x]["ft_decision"]]
    inc = [x for x in both if cl[x]["ft_decision"] == gm[x]["ft_decision"] == "INCLUDE"]
    for f in EXACT + SETS:
        same = lambda x: (as_set(cl[x][f]) == as_set(str(gm[x].get(f, "")))) if f in SETS else \
            cl[x][f].strip().upper() == str(gm[x].get(f, "")).strip().upper()
        agree = [x for x in inc if same(x)]
        res["fields_on_both_include"][f] = {"n": len(inc), "agree": len(agree), "pct": round(100 * len(agree) / max(1, len(inc)), 1)}
        if f in ("task", "paradigm", "production", "artefacts"):  # the fields the paper's counts depend on
            adj += [{"record_id": x, "title": cl[x]["title"], "field": f, "claude": cl[x][f], "gemini": gm[x].get(f, ""),
                     "claude_notes": cl[x]["notes"], "gemini_notes": gm[x].get("notes", "")} for x in inc if not same(x)]
    out = PROC / "dual_extraction"
    out.mkdir(exist_ok=True)
    (out / "agreement.json").write_text(json.dumps(res, indent=2, default=dict), encoding="utf-8")
    # keep human decisions (final, by, auto_evidence) from an earlier run of this script
    old_path = out / "to_adjudicate.csv"
    old = {(o["record_id"], o["field"]): o for o in csv.DictReader(old_path.open(encoding="utf-8"))} if old_path.exists() else {}
    for a in adj:
        o = old.get((a["record_id"], a["field"]), {})
        for k in ("final", "by", "auto_evidence"):
            a[k] = o.get(k, "")
    with old_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["record_id", "title", "field", "claude", "gemini", "final", "by",
                                           "auto_evidence", "claude_notes", "gemini_notes"])
        w.writeheader()
        w.writerows(adj)
    print(json.dumps(res, indent=2, default=dict))
    print(f"{len(adj)} disagreements -> {out / 'to_adjudicate.csv'}")


if __name__ == "__main__":
    main()
