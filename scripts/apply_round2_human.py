"""Round 2 of adjudication: write the authors' decisions back into to_adjudicate.csv and finalise the evaluation setting.

Usage: python3 scripts/apply_round2_human.py   (then apply_adjudication.py, then merge_extraction.py)
Reads : data/processed/dual_extraction/human/
          round2_quickpass_expanded.csv   quick pass over model suggestions (accepted rows -> suggestion value)
          round2_rule_resolutions.csv     rows resolved by a written rule (artefacts link rule; production superseded)
          round2_discussion_filled.csv    rows decided jointly by both authors
          round2_recheck_{A,B}_filled.csv random 20% of accepted rows, re-checked against the PDF by the other author
          round2_author_decisions.csv     later decisions by one author with a written reason (confirmed_by: the other)
        data/processed/recode/evaluation_setting.csv   model coding of the evaluation setting
Writes: data/processed/dual_extraction/to_adjudicate.csv   (columns final, by filled for round-2 rows)
        data/processed/recode/evaluation_setting_final.csv (settings, primary, source of the value)
        data/processed/dual_extraction/round2_summary.json (counts for the methods section)
Precedence for a row: author decision > discussion > second-reader re-check > rule > quick pass.
"""
import csv
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
H = PROC / "dual_extraction" / "human"


def suggestion_value(s):
    m = re.match(r"SUGGEST (.*?) \|\|", s or "")
    return m.group(1).strip() if m else ""


def setting(value):
    """'prod-replay;testbed (prod-replay)' or 'testbed;demo (primary testbed)' -> (['prod-replay','testbed'], 'prod-replay')"""
    m = re.match(r"\s*(.*?)\s*\((?:primary )?(.*?)\)\s*$", value)
    if not m:
        return None
    settings = [s.strip() for s in m.group(1).split(";") if s.strip()]
    return settings, m.group(2).strip()


def read(name):
    p = H / name
    return list(csv.DictReader(p.open(encoding="utf-8"))) if p.exists() else []


def main():
    final = {}  # (record_id, field) -> (value, by)
    for r in read("round2_quickpass_expanded.csv"):
        if r["status"] == "accepted":
            final[(r["record_id"], r["field"])] = (r["expanded"], f"{r['by']} quick pass (suggestion accepted)")
    for r in read("round2_rule_resolutions.csv"):
        final[(r["record_id"], r["field"])] = (r["resolved"], "rule")
    rechecks = []
    for n in "AB":
        for r in read(f"round2_recheck_{n}_filled.csv"):
            final[(r["record_id"], r["field"])] = (r["final"].strip(), f"{n} second reader (PDF)")
            rechecks.append(r)
    for r in read("round2_discussion_filled.csv"):
        final[(r["record_id"], r["field"])] = (r["final"].strip(), "A+B discussion")
    for r in read("round2_author_decisions.csv"):
        conf = f", confirmed by {r['confirmed_by']}" if r["confirmed_by"].strip() else ", to be confirmed"
        final[(r["record_id"], r["field"])] = (r["final"].strip(), f"{r['by']} decision ({r['reason'][:60]}...{conf})")

    # 1. adjudication table
    path = PROC / "dual_extraction" / "to_adjudicate.csv"
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    filled = Counter()
    for r in rows:
        k = (r["record_id"], r["field"])
        if k in final and (not r["final"].strip() or " decision (" in final[k][1]):  # an author decision overrides
            v, by = final[k]
            if v == "superseded":  # production disagreements: replaced by the evaluation setting
                r["final"], r["by"] = "", "superseded by eval_setting"
            else:
                r["final"], r["by"] = v, by
            filled[by.split(" (")[0]] += 1
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    still_open = [(r["record_id"], r["field"]) for r in rows if not r["final"].strip() and r["by"] != "superseded by eval_setting"]

    # 2. evaluation setting: model coding, overridden by the authors' value where they checked it
    es = {r["record_id"]: r for r in csv.DictReader((PROC / "recode" / "evaluation_setting.csv").open(encoding="utf-8"))}
    # audit of every `deployed` study against the rule "outcomes of real production use are reported"
    audit = {}
    for p in sorted((PROC / "recode").glob("deployed_audit_*_out.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                a = json.loads(line)
                audit[a["record_id"]] = a
    conflicts = []
    out = []
    for rid, r in es.items():
        settings, primary, src = r["settings"].split(";"), r["primary"], f"model ({r['confidence']} confidence)"
        a = audit.get(rid)
        if a and a["verdict"] == "downgrade":
            settings, primary, src = a["settings"], a["primary"], "deployed audit (downgraded)"
        if (rid, "eval_setting") in final:
            parsed = setting(final[(rid, "eval_setting")][0])
            if parsed:
                if a and a["verdict"] == "downgrade" and parsed[1] != a["primary"]:  # the authors' value wins; reported
                    conflicts.append({"record_id": rid, "authors": parsed[1], "audit": a["primary"]})
                settings, primary = parsed
                src = final[(rid, "eval_setting")][1]
        out.append({"record_id": rid, "settings": ";".join(settings), "primary": primary, "source": src,
                    "evidence": r["evidence"]})
    with (PROC / "recode" / "evaluation_setting_final.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["record_id", "settings", "primary", "source", "evidence"])
        w.writeheader()
        w.writerows(out)

    def proposed(r):  # the value the model proposed, or None when the round-1 hint only asked to check the links
        v = suggestion_value(r["suggestion"])
        if r["field"] == "eval_setting":
            p = setting(v)
            return f"{';'.join(p[0])} ({p[1]})" if p else None
        return None if v.startswith(("check:", "likely")) else v

    def same(r):
        p = proposed(r)
        if r["field"] == "eval_setting":
            a, b = setting(r["final"]), setting(p) if p else None
            return bool(a and b and set(a[0]) == set(b[0]) and a[1] == b[1])
        return r["final"].strip().upper() == p.upper()

    definite = [r for r in rechecks if proposed(r)]
    def kind(by):  # stable counts over the whole table (not only rows filled in this run)
        for k in ("quick pass", "second reader", "discussion", "superseded", "decision"):
            if k in by:
                return k
        return "rule" if by == "rule" else "round 1 (A+B)" if by else "open"
    by_kind = Counter(kind(r["by"]) for r in rows)
    summary = {"filled_in_to_adjudicate": dict(by_kind), "still_open": still_open,
               "second_reader": {"rows": len(rechecks),
                                 "quote_found": sum(r["quote_found"].strip().lower() == "yes" for r in rechecks),
                                 "with_definite_proposal": len(definite),
                                 "proposal_confirmed": sum(same(r) for r in definite),
                                 "decided_by_reader_no_proposal": len(rechecks) - len(definite)},
               "eval_setting_sources": dict(Counter(o["source"].split(" (")[0] for o in out)),
               "deployed_audit": {"checked": len(audit), "kept": sum(a["verdict"] == "keep" for a in audit.values()),
                                  "downgraded": sum(a["verdict"] == "downgrade" for a in audit.values()),
                                  "conflicts_with_authors": conflicts}}
    (PROC / "dual_extraction" / "round2_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
