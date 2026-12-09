"""Risk of bias (protocol/risk_of_bias.md): combine the model judgements with D1, apply the authors' checks, write the
table, the macros and the samples for the human check.

Usage: python3 scripts/make_rob_table.py   (after the model pass; again after the authors fill the check sheets)
Reads : data/processed/rob/rob_batch_NN_out.jsonl        model judgements for D2-D5 and own_benchmark, with quotes
        data/processed/extraction.csv                    evaluation setting (D1), task, paradigm
        data/processed/rob/human/rob_check_{A,B}_filled.csv   the authors' checks (when they exist)
        data/processed/rob/human/rob_discussion_filled.csv    rows decided together (when it exists)
Writes: data/processed/rob/rob_final.csv                 one row per study: D1-D5, overall, source of each value
        data/processed/rob/human/rob_check_{A,B}.csv     (first run only) sheets for the authors
        paper/tables/rob.tex, paper/rob_numbers.tex      table and macros for the paper
D1 rule: low if a setting is deployed or prod-replay, or a public benchmark not built by the authors; high if the study
is a demonstration only; some concerns otherwise (own fault injection on a testbed, or an own benchmark).
Overall: high if any domain is high; low if every applicable domain is low; some concerns otherwise.
Check sample (rows = one domain of one study): every row the model rated high, split between the authors by study;
BOTH_HIGH high rows and BOTH_OTHER other rows are in both sheets, for agreement. Precedence: discussion > the author's check > model.
"""
import csv
import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
ROB = PROC / "rob"
HUM = ROB / "human"
DOM = ["D1", "D2", "D3", "D4", "D5"]
LEVELS = ["low", "some", "high"]
NAME = {"D1": "Evaluation data and faults", "D2": "Ground truth and outcome", "D3": "Comparators",
        "D4": "Leakage and tuning on test data", "D5": "Variability and selective reporting"}
BOTH_HIGH, BOTH_OTHER = 10, 10
PAR = ["NONAGENT", "WORKFLOW", "AGENT", "HYBRID"]
PAR_NAME = {"NONAGENT": "Non-agentic", "WORKFLOW": "Workflow / SOP", "AGENT": "Autonomous agent(s)", "HYBRID": "Hybrid"}
EVAL = ["deployed", "prod-replay", "testbed", "benchmark", "demo"]
EVAL_NAME = {"deployed": "Deployed", "prod-replay": "Production replay", "testbed": "Testbed", "benchmark": "Benchmark",
             "demo": "Demonstration"}


def d1(row, own):
    s = set(row["eval_settings"].split(";"))
    if s & {"deployed", "prod-replay"}:
        return "low"
    if "benchmark" in s and own != "yes":
        return "low"
    if s == {"demo"}:
        return "high"
    return "some"


def overall(j):
    vals = [v for v in j.values() if v != "na"]
    return "high" if "high" in vals else "low" if all(v == "low" for v in vals) else "some"


def read(p):
    return list(csv.DictReader(p.open(encoding="utf-8"))) if p.exists() else []


def main():
    ext = {r["record_id"]: r for r in csv.DictReader((PROC / "extraction.csv").open(encoding="utf-8"))
           if r["ft_decision"] == "INCLUDE"}
    model = {}
    for p in sorted(ROB.glob("rob_batch_*_out.jsonl")):
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                o = json.loads(line)
                model[o["record_id"]] = o
    missing = sorted(set(ext) - set(model))
    if missing:
        print(f"{len(missing)} studies have no model judgement yet; tables not written")
        return

    rows = {}
    for rid, r in ext.items():
        o = model[rid]
        j = {"D1": d1(r, o["own_benchmark"]["v"]), **{d: o[d]["j"] for d in DOM[1:]}}
        ev = {"D1": f"evaluation setting {r['eval_settings']}; own benchmark {o['own_benchmark']['v']}: "
                    f"{o['own_benchmark']['evidence']}", **{d: o[d]["evidence"] for d in DOM[1:]}}
        rows[rid] = {"j": j, "ev": ev, "src": {d: "rule" if d == "D1" else "model" for d in DOM},
                     "confidence": o.get("confidence", "")}

    # sheets for the authors (written once, so the sample stays fixed). One row = one domain of one study.
    HUM.mkdir(parents=True, exist_ok=True)
    if not (HUM / "rob_check_A.csv").exists():
        rnd = random.Random(591)
        cells = [(rid, d) for rid in sorted(rows) for d in DOM[1:]]
        high = [c for c in cells if rows[c[0]]["j"][c[1]] == "high"]
        other = [c for c in cells if rows[c[0]]["j"][c[1]] != "high"]
        rnd.shuffle(high)
        rnd.shuffle(other)
        both = high[:BOTH_HIGH] + other[:BOTH_OTHER]
        high = high[BOTH_HIGH:]
        # split the remaining high rows by study, so each author opens a study's PDF only once
        studies = sorted({rid for rid, _ in high})
        rnd.shuffle(studies)
        n_rows = Counter(rid for rid, _ in high)
        load, owner = {"A": 0, "B": 0}, {}
        for rid in sorted(studies, key=lambda r: -n_rows[r]):  # largest first, to the author with fewer rows
            who = min(load, key=lambda k: (load[k], k))
            owner[rid], load[who] = who, load[who] + n_rows[rid]
        sel = {w: both + [c for c in high if owner[c[0]] == w] for w in "AB"}
        txt = {}
        for b in ROB.glob("rob_batch_??.json"):
            for m in json.loads(b.read_text(encoding="utf-8")):
                txt[m["record_id"]] = Path(m["txt"]).stem

        def pdf(rid):
            for d in ("pdf", "manual", "inbox"):
                f = ROOT / "data" / "fulltext" / d / f"{txt[rid]}.pdf"
                if f.exists():
                    return str(f.relative_to(ROOT))
            return f"data/fulltext/txt/{txt[rid]}.txt"
        fields = ["record_id", "title", "pdf_txt", "domain", "model", "evidence", "quote_found", "final", "comment"]
        for who, cs in sel.items():
            with (HUM / f"rob_check_{who}.csv").open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=fields)
                w.writeheader()
                for rid, d in sorted(cs, key=lambda c: (ext[c[0]]["title"], c[1])):
                    w.writerow({"record_id": rid, "title": ext[rid]["title"], "pdf_txt": pdf(rid), "domain": d,
                                "model": rows[rid]["j"][d], "evidence": rows[rid]["ev"][d]})
        (HUM / "sample.json").write_text(json.dumps({k: [list(c) for c in v] for k, v in
                                                     {"both": both, **sel}.items()}, indent=1), encoding="utf-8")

    # the authors' checks, then joint decisions
    checks = {}
    for who in "AB":
        for c in read(HUM / f"rob_check_{who}_filled.csv"):
            if c["final"].strip():
                checks.setdefault((c["record_id"], c["domain"]), {})[who] = c["final"].strip().lower()
    for (rid, d), by in checks.items():
        vals = set(by.values())
        if len(vals) == 1:
            rows[rid]["j"][d], rows[rid]["src"][d] = vals.pop(), "+".join(sorted(by))
    for c in read(HUM / "rob_discussion_filled.csv"):
        rows[c["record_id"]]["j"][c["domain"]] = c["final"].strip().lower()
        rows[c["record_id"]]["src"][c["domain"]] = "A+B discussion"
    disagree = [(k, v) for k, v in checks.items() if len(set(v.values())) > 1]

    with (ROB / "rob_final.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["record_id"] + DOM + ["overall"] + [f"{d}_source" for d in DOM] + [f"{d}_evidence" for d in DOM])
        for rid in sorted(rows):
            x = rows[rid]
            w.writerow([rid] + [x["j"][d] for d in DOM] + [overall(x["j"])] + [x["src"][d] for d in DOM]
                       + [x["ev"][d] for d in DOM])

    n = len(rows)
    ov = Counter(overall(x["j"]) for x in rows.values())
    pct = lambda a, b: round(100 * a / b) if b else 0
    mac = {"nRoB": n, "nRoBLow": ov["low"], "nRoBSome": ov["some"], "nRoBHigh": ov["high"],
           "nRoBLowPct": pct(ov["low"], n), "nRoBSomePct": pct(ov["some"], n), "nRoBHighPct": pct(ov["high"], n),
           "nRoBNotHigh": n - ov["high"], "nRoBChecked": len({k[0] for k in checks}),
           "nRoBDisagree": len(disagree),
           "nRoBHighCells": sum(x["j"][d] == "high" for x in rows.values() for d in DOM[1:])}
    for d in DOM:
        c = Counter(x["j"][d] for x in rows.values())
        for lv in LEVELS:
            mac[f"nRoB{d}{lv.capitalize()}"] = c[lv]
            mac[f"nRoB{d}{lv.capitalize()}Pct"] = pct(c[lv], n)
    for e in EVAL:
        sub = [x for rid, x in rows.items() if ext[rid]["eval_primary"] == e]
        mac[f"pRoBHigh{e.replace('-', '').capitalize()}"] = pct(sum(overall(x["j"]) == "high" for x in sub), len(sub))
    for p in PAR:
        sub = [x for rid, x in rows.items() if ext[rid]["paradigm"] == p]
        mac[f"pRoBHigh{p.capitalize()}"] = pct(sum(overall(x["j"]) == "high" for x in sub), len(sub))
    names = {"D1": "One", "D2": "Two", "D3": "Three", "D4": "Four", "D5": "Five"}  # LaTeX names cannot hold digits
    lines = ["% Generated by scripts/make_rob_table.py; do not edit by hand."]
    for k, v in mac.items():
        for d, w_ in names.items():
            k = k.replace(d, w_)
        lines.append(f"\\newcommand{{\\{k}}}{{{v}}}")
    (ROOT / "paper" / "rob_numbers.tex").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # table: domains x judgement, then overall by evaluation setting and paradigm
    t = ["% Generated by scripts/make_rob_table.py", "\\begin{table}[!htbp]", "\\centering",
         "\\caption{Risk of bias of the included studies (n = \\nCorpus; protocol in Section~\\ref{sec:fulltext}). Upper "
         "part: judgement per domain; lower part: overall judgement by evaluation setting and paradigm, in \\% of the "
         "row. n/a: no methods compared (D3 only).}",
         "\\label{tab:rob}", "\\small", "\\begin{tabular}{lrrrr}", "\\toprule",
         "Domain & Low & Some concerns & High & n/a \\\\", "\\midrule"]
    for d in DOM:
        c = Counter(x["j"][d] for x in rows.values())
        t.append(f"{d}. {NAME[d]} & {c['low']} & {c['some']} & {c['high']} & {c['na'] or '--'} \\\\")
    t += ["\\midrule", f"Overall & {ov['low']} & {ov['some']} & {ov['high']} & -- \\\\", "\\midrule",
          "\\multicolumn{5}{l}{\\textit{Overall judgement (\\%) by evaluation setting}} \\\\"]

    def prow(label, sub):
        c = Counter(overall(x["j"]) for x in sub)
        return (f"\\quad {label} (n = {len(sub)}) & {pct(c['low'], len(sub))} & {pct(c['some'], len(sub))} & "
                f"{pct(c['high'], len(sub))} & \\\\")
    t += [prow(EVAL_NAME[e], [x for rid, x in rows.items() if ext[rid]["eval_primary"] == e]) for e in EVAL]
    t += ["\\multicolumn{5}{l}{\\textit{Overall judgement (\\%) by paradigm}} \\\\"]
    t += [prow(PAR_NAME[p], [x for rid, x in rows.items() if ext[rid]["paradigm"] == p]) for p in PAR]
    t += ["\\bottomrule", "\\end{tabular}", "\\end{table}"]
    (ROOT / "paper" / "tables" / "rob.tex").write_text("\n".join(t) + "\n", encoding="utf-8")
    print(f"{n} studies: overall {dict(ov)}; checked by authors {mac['nRoBChecked']}, disagreements {len(disagree)}")
    for d in DOM:
        print(" ", d, dict(Counter(x["j"][d] for x in rows.values())))


if __name__ == "__main__":
    main()
