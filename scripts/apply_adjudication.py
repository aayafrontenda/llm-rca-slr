"""Apply the authors' adjudication of Claude-vs-Gemini disagreements to the extraction table.

Usage: python3 scripts/apply_adjudication.py   (then python3 scripts/merge_extraction.py)
Reads : data/processed/dual_extraction/to_adjudicate.csv (rows with a filled `final`),
        ../gemini-extraction/output/gemini_extraction.jsonl (taxonomy fields for studies Claude had excluded)
Writes: data/processed/extraction/zz_adjudication.jsonl (patch rows; merge_extraction applies zz_* files last)
For ft_decision rows, `final` is e.g. "INCLUDE IC" or "EXCLUDE EC7". When a study Claude excluded becomes INCLUDE, its
taxonomy fields are taken from Gemini's extraction (Claude left them empty). For field rows, `final` is the value.
"""
import csv
import json
from pathlib import Path

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
GEM = ROOT.parent / "gemini-extraction" / "output" / "gemini_extraction.jsonl"
FIELDS = ["domain", "task", "paradigm", "multi_agent", "modalities", "knowledge", "llms", "datasets", "production",
          "metrics", "headline_result", "artefacts", "qac"]


def main():
    gem = {}
    if GEM.exists():
        for line in GEM.read_text(encoding="utf-8").splitlines():
            if line.strip():
                g = json.loads(line)
                gem[g["record_id"]] = g
    patch = {}
    n_dec = n_fld = 0
    for r in csv.DictReader((PROC / "dual_extraction" / "to_adjudicate.csv").open(encoding="utf-8")):
        final = r["final"].strip()
        if not final:
            continue
        p = patch.setdefault(r["record_id"], {"record_id": r["record_id"]})
        if r["field"] == "ft_decision":
            dec, _, code = final.partition(" ")
            p["ft_decision"], p["ft_code"] = dec, code or ("IC" if dec == "INCLUDE" else "")
            p["adjudication"] = f"{r['by']}: {final} (Claude {r['claude']}, Gemini {r['gemini']})"
            if dec == "INCLUDE" and r["claude"].startswith("EXCLUDE") and r["record_id"] in gem:
                for f in FIELDS:
                    p.setdefault(f, gem[r["record_id"]].get(f, ""))
                p["notes"] = "Fields from the second extractor (full PDF). " + gem[r["record_id"]].get("notes", "")
            n_dec += 1
        else:
            p[r["field"]] = final
            n_fld += 1
    out = PROC / "extraction" / "zz_adjudication.jsonl"
    out.write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in patch.values()), encoding="utf-8")
    print(f"{n_dec} decisions, {n_fld} field values -> {out}")


if __name__ == "__main__":
    main()
