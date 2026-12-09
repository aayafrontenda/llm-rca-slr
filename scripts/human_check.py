"""Funnel step 5: blind human check of Claude's screening on a 20% sample, and agreement statistics.

Usage:
  python3 scripts/human_check.py sample   # writes the blind sheets for both reviewers
  python3 scripts/human_check.py score [suffix]   # after both sheets are filled in: agreement report

Design (163 records = 20% of 817):
  - stratified random sample, proportional to Claude's decisions (KEEP = INCLUDE or UNSURE, DROP = EXCLUDE)
  - reviewer A screens 100, reviewer B screens 100, 37 records are screened by both
  - the sheets contain no Claude labels (blind)
Metrics, on the binary KEEP/DROP decision used at this stage:
  percent agreement Po, Cohen's kappa, Gwet's AC1, and Claude's recall/precision against the human decision
  (on the 37 overlap records the human decision is the consensus after discussion, column `consensus`).
"""
import csv
import random
import sys
from pathlib import Path

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "processed"
HC = OUT / "human_check"
SEED, N_TOTAL, N_OVERLAP, N_EACH = 2026, 163, 37, 100
SHEET_FIELDS = ["record_id", "title", "abstract", "decision", "code", "notes"]


def keep(decision):
    return "KEEP" if decision.strip().upper() in ("INCLUDE", "UNSURE") else "DROP"


def sample():
    claude = list(csv.DictReader((OUT / "screen_llm.csv").open()))
    abstracts = {r["record_id"]: r["abstract"] for r in csv.DictReader((OUT / "records_screen.csv").open())}
    rng = random.Random(SEED)
    strata = {"KEEP": [r for r in claude if keep(r["decision"]) == "KEEP"],
              "DROP": [r for r in claude if keep(r["decision"]) == "DROP"]}
    picked = []
    for name, rows in strata.items():
        k = round(N_TOTAL * len(rows) / len(claude))
        picked += rng.sample(rows, k)
    picked = picked[:N_TOTAL]
    rng.shuffle(picked)
    overlap, rest = picked[:N_OVERLAP], picked[N_OVERLAP:]
    a = overlap + rest[:N_EACH - N_OVERLAP]
    b = overlap + rest[N_EACH - N_OVERLAP:]
    HC.mkdir(parents=True, exist_ok=True)
    for who, rows in (("A_aldiyar", a), ("B_bekarys", b)):
        rows = rows[:]
        rng.shuffle(rows)
        with (HC / f"sheet_{who}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=SHEET_FIELDS)
            w.writeheader()
            for r in rows:
                w.writerow({"record_id": r["record_id"], "title": r["title"],
                            "abstract": abstracts[r["record_id"]], "decision": "", "code": "", "notes": ""})
    with (HC / "sample_ids.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["record_id", "in_A", "in_B", "overlap"])
        ids_a, ids_b = {r["record_id"] for r in a}, {r["record_id"] for r in b}
        for r in picked:
            rid = r["record_id"]
            w.writerow([rid, rid in ids_a, rid in ids_b, rid in ids_a and rid in ids_b])
    print(f"sample {len(picked)} (KEEP {sum(keep(r['decision'])=='KEEP' for r in picked)}), "
          f"A {len(a)}, B {len(b)}, overlap {len(overlap)} -> {HC}")


def kappa_ac1(x, y):
    n = len(x)
    po = sum(i == j for i, j in zip(x, y)) / n
    p1 = sum(v == "KEEP" for v in x) / n
    p2 = sum(v == "KEEP" for v in y) / n
    pe_k = p1 * p2 + (1 - p1) * (1 - p2)
    kappa = (po - pe_k) / (1 - pe_k) if pe_k < 1 else 1.0
    pi = (p1 + p2) / 2
    pe_g = 2 * pi * (1 - pi)
    ac1 = (po - pe_g) / (1 - pe_g) if pe_g < 1 else 1.0
    return po, kappa, ac1


def score():
    claude = {r["record_id"]: keep(r["decision"]) for r in csv.DictReader((OUT / "screen_llm.csv").open())}
    sheets = {}
    for who in ("A_aldiyar", "B_bekarys"):
        suffix = sys.argv[2] if len(sys.argv) > 2 else ""  # e.g. "_v2" to score sheet_A_aldiyar_v2.csv
        rows = list(csv.DictReader((HC / f"sheet_{who}{suffix}.csv").open(encoding="utf-8-sig")))
        empty = [r["record_id"] for r in rows if not r["decision"].strip()]
        if empty:
            sys.exit(f"{who}: {len(empty)} rows without a decision, e.g. {empty[:3]}")
        sheets[who] = {r["record_id"]: keep(r["decision"]) for r in rows}
    a, b = sheets["A_aldiyar"], sheets["B_bekarys"]
    overlap = sorted(set(a) & set(b))

    consensus_path = HC / "consensus.csv"
    consensus = {}
    if consensus_path.exists():
        consensus = {r["record_id"]: keep(r["consensus"]) for r in csv.DictReader(consensus_path.open())
                     if r.get("consensus", "").strip()}
    human = {**a, **b}
    for rid in overlap:
        human[rid] = consensus.get(rid, a[rid] if a[rid] == b[rid] else "KEEP")  # unresolved → KEEP (conservative)

    def report(label, x, y):
        po, k, ac1 = kappa_ac1(x, y)
        print(f"{label:28s} n={len(x):3d}  Po={po:.3f}  kappa={k:.3f}  AC1={ac1:.3f}")

    ids = sorted(human)
    print("== Agreement on KEEP/DROP ==")
    report("Human A vs Human B", [a[i] for i in overlap], [b[i] for i in overlap])
    report("Claude vs Human A", [claude[i] for i in sorted(a)], [a[i] for i in sorted(a)])
    report("Claude vs Human B", [claude[i] for i in sorted(b)], [b[i] for i in sorted(b)])
    report("Claude vs Human (all)", [claude[i] for i in ids], [human[i] for i in ids])

    tp = sum(claude[i] == "KEEP" and human[i] == "KEEP" for i in ids)
    fn = sum(claude[i] == "DROP" and human[i] == "KEEP" for i in ids)
    fp = sum(claude[i] == "KEEP" and human[i] == "DROP" for i in ids)
    tn = sum(claude[i] == "DROP" and human[i] == "DROP" for i in ids)
    print("\n== Confusion matrix (rows: human, cols: Claude) ==")
    print(f"               Claude KEEP  Claude DROP\nHuman KEEP     {tp:11d}  {fn:11d}\nHuman DROP     {fp:11d}  {tn:11d}")
    print(f"Claude recall = {tp/(tp+fn):.3f}  precision = {tp/(tp+fp):.3f}" if tp + fn and tp + fp else "")
    disagreements = [i for i in ids if claude[i] != human[i]]
    with (HC / "disagreements.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["record_id", "claude", "human", "resolution", "note"])
        for i in disagreements:
            w.writerow([i, claude[i], human[i], "", ""])
    print(f"\n{len(disagreements)} Claude-human disagreements written to {HC / 'disagreements.csv'} for discussion")
    unresolved = [i for i in overlap if a[i] != b[i] and i not in consensus]
    if unresolved:
        print(f"{len(unresolved)} A/B disagreements on overlap have no consensus yet: add them to {consensus_path}")


if __name__ == "__main__":
    {"sample": sample, "score": score}[sys.argv[1] if len(sys.argv) > 1 else "sample"]()
