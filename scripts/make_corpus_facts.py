"""Corpus facts for Sections 4, 5 and 7 (taxonomy, telemetry/knowledge, synthesis), generated from the extraction table.

Usage: python3 scripts/make_corpus_facts.py
Reads : data/processed/extraction.csv (INCLUDE rows), data/processed/bib_keys.csv
Writes: paper/notes/corpus_facts.md         (counts + per-study lists, for the writers)
        paper/tables/taxonomy_matrix.tex    (paradigm x task table, cited as Table~\\ref{tab:taxmatrix})
        paper/tables/eval_setting.tex       (task and paradigm x evaluation setting, Table~\\ref{tab:evalsetting})
Evaluation setting: the strongest setting a study reports (column eval_primary, protocol/evaluation_setting.md).
"Real production" = deployed or prod-replay; it replaces the binary production field of the first draft.
        corpus_macros() is imported by make_numbers.py so every count in the text is a macro in numbers.tex.
"""
import csv
import re
from collections import Counter
from pathlib import Path

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
PAR = ["NONAGENT", "WORKFLOW", "AGENT", "HYBRID", "NA"]
PAR_NAME = {"NONAGENT": "Non-agentic", "WORKFLOW": "Workflow / SOP", "AGENT": "Autonomous agent(s)",
            "HYBRID": "LLM + graph/causal hybrid", "NA": "No new method"}
TASK = ["TRIAGE", "RCL", "E2E", "BENCH", "EMPIRICAL"]
TASK_NAME = {"TRIAGE": "Triage", "RCL": "RC localization", "E2E": "End-to-end", "BENCH": "Benchmark", "EMPIRICAL": "Empirical"}
MOD = {"L": "logs", "M": "metrics", "T": "traces", "K": "tickets / incident reports", "A": "alerts", "C": "code / config"}
KNOW = ["TOOLS", "RAG", "GRAPH", "SOP", "FT", "MEMORY", "CAUSAL"]
LLM_FAM = {  # family -> (regex, open weights?)
    "GPT / OpenAI": (r"gpt|openai|chatgpt|\bo[134](-mini)?\b|davinci|codex|curie", False),
    "Claude": (r"claude", False), "Gemini": (r"gemini|palm", False),
    "Qwen": (r"qwen|qwq", True), "Llama": (r"llama|vicuna", True), "DeepSeek": (r"deepseek", True),
    "Mistral": (r"mistral|mixtral", True), "Phi": (r"\bphi-?\d", True), "GLM": (r"glm", True),
}
EVAL = ["deployed", "prod-replay", "testbed", "benchmark", "demo"]  # strongest first
EVAL_NAME = {"deployed": "Deployed", "prod-replay": "Prod.\\ replay", "testbed": "Testbed", "benchmark": "Benchmark",
             "demo": "Demo"}
REAL = ("deployed", "prod-replay")
KEY = {"llms_not_stated": r"^\s*not stated"}


def load():
    keys = {r["record_id"]: r["bibkey"] for r in csv.DictReader((PROC / "bib_keys.csv").open())}
    rows = [dict(r, bibkey=keys.get(r["record_id"], "NO-KEY")) for r in csv.DictReader((PROC / "extraction.csv").open())
            if r["ft_decision"] == "INCLUDE"]
    for r in rows:
        r["mods"] = {m for m in re.split(r"[,\s]+", r["modalities"].upper()) if m in MOD}
        r["know"] = {k for k in re.split(r"[,\s]+", r["knowledge"].upper()) if k in KNOW}
        low = r["llms"].lower()
        r["fams"] = {f for f, (rx, _) in LLM_FAM.items() if re.search(rx, low)}
    return rows


def corpus_macros():
    rows = load()
    n = len(rows)
    m = {"nCorpus": n}
    roman = dict(zip(PAR, ["NonAgent", "Workflow", "Agent", "Hybrid", "NoMethod"]))
    for p in PAR:
        m["nPar" + roman[p]] = sum(r["paradigm"] == p for r in rows)
    for t, name in zip(TASK, ["Triage", "RCL", "EtoE", "Bench", "Empirical"]):
        m["nTask" + name] = sum(r["task"] == t for r in rows)
    for y in ("2023", "2024", "2025", "2026"):
        m["nYear" + {"2023": "A", "2024": "B", "2025": "C", "2026": "D"}[y]] = sum(r["year"] == y for r in rows)
    m["nMultiAgent"] = sum(r["multi_agent"] == "yes" for r in rows)
    m["nMultiAgentOfAgent"] = sum(r["multi_agent"] == "yes" and r["paradigm"] == "AGENT" for r in rows)
    for k, name in zip("LMTKAC", ["Logs", "Metrics", "Traces", "Tickets", "Alerts", "Code"]):
        m["nMod" + name] = sum(k in r["mods"] for r in rows)
    m["nLMT"] = sum({"L", "M", "T"} <= r["mods"] for r in rows)
    m["nUnimodal"] = sum(len(r["mods"]) == 1 for r in rows)
    m["nTicketsOnly"] = sum(r["mods"] == {"K"} for r in rows)
    for k, name in zip(KNOW, ["Tools", "RAG", "Graph", "SOP", "FT", "Memory", "Causal"]):
        m["nKnow" + name] = sum(k in r["know"] for r in rows)
    m["nKnowNone"] = sum(not r["know"] for r in rows)
    for f, name in zip(LLM_FAM, ["GPT", "Claude", "Gemini", "Qwen", "Llama", "DeepSeek", "Mistral", "Phi", "GLM"]):
        m["nLLM" + name] = sum(f in r["fams"] for r in rows)
    m["nLLMOpen"] = sum(any(LLM_FAM[f][1] for f in r["fams"]) for r in rows)
    m["nLLMClosedOnly"] = sum(bool(r["fams"]) and not any(LLM_FAM[f][1] for f in r["fams"]) for r in rows)
    m["nLLMNotStated"] = sum(not r["fams"] for r in rows)
    for e, name in zip(EVAL, ["Deployed", "Replay", "Testbed", "Benchmark", "Demo"]):
        m["nEval" + name] = sum(r["eval_primary"] == e for r in rows)
    m["nEvalReal"] = sum(r["eval_primary"] in REAL for r in rows)
    m["nArtefacts"] = sum(r["artefacts"] == "yes" for r in rows)
    for d, name in zip(["MS", "CLOUD", "GPU", "PIPE", "DB"], ["MS", "Cloud", "GPU", "Pipe", "DB"]):
        m["nDom" + name] = sum(r["domain"] == d for r in rows)
    m["nAgentYearD"] = sum(r["paradigm"] == "AGENT" and r["year"] == "2026" for r in rows)
    m["nAgentEarly"] = sum(r["paradigm"] == "AGENT" and r["year"] in ("2023", "2024") for r in rows)
    m["nEarly"] = sum(r["year"] in ("2023", "2024") for r in rows)
    m["nNonAgentEarly"] = sum(r["paradigm"] == "NONAGENT" and r["year"] in ("2023", "2024") for r in rows)
    from make_eval_pack import DATASETS  # same dataset patterns as the Section 6 fact pack
    m["nPrivateData"] = sum("private" in r["datasets"].lower() for r in rows)
    m["nNoPublicData"] = sum(not any(re.search(rx, r["datasets"].lower()) for rx in DATASETS.values()) for r in rows)
    for yr, yn in (("2025", "C"), ("2026", "D")):
        for p, pn in (("HYBRID", "Hybrid"), ("AGENT", "Agent")):
            m[f"n{pn}Year{yn}"] = sum(r["paradigm"] == p and r["year"] == yr for r in rows)
    # Section 6: datasets (full extracted field, not the truncated appendix column), metrics, quality scores
    DS = {"OnlineBoutique": r"online-?\s?boutique|onlineboutique|hipster|online-butique",
          "TrainTicket": r"train-?\s?ticket", "AIOpsChallenge": r"aiops\s*-?\s*challenge|aiops\s*20\d\d|ccf",
          "OpenRCA": r"openrca", "RCAEval": r"rcaeval|\bre[123]\b", "DeathStar": r"deathstar|social\s?network|hotel\s?reserv",
          "AIOpsLab": r"aiopslab", "SockShop": r"sock-?\s?shop", "Loghub": r"loghub|\bhdfs\b|\bbgl\b"}
    for k, rx in DS.items():
        m["nDs" + k] = sum(bool(re.search(rx, r["datasets"].lower())) for r in rows)
    m["nRealAndArt"] = sum(r["eval_primary"] in REAL and r["artefacts"] == "yes" for r in rows)
    TOPK = r"top-?\s?\d|acc@|ac@|hr@|avg@|\bmrr\b|recall@|hit\s?rate|map@|ndcg|a@\d|pr@"
    met = [r["metrics"].lower() for r in rows]
    m["nMetTopK"] = sum(bool(re.search(TOPK, x)) for x in met)
    m["nMetAccuracy"] = sum("accuracy" in x and not re.search(TOPK + r"|precision|recall|\bf1\b", x) for x in met)
    m["nMetJudge"] = sum(bool(re.search(r"judge", x)) for x in met)
    m["nMetHuman"] = sum(bool(re.search(r"human|user study|expert|manual (evaluation|correctness|assessment|scor)|engineer (rating|feedback)", x)) for x in met)
    m["nMetCost"] = sum(bool(re.search(r"cost|token|latency|time per|diagnosis time|runtime|inference time|seconds|wall-?clock|overhead|mttd|\$", x)) for x in met)
    def qs(r):
        v = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", r["qac"])]
        return sum(v) if len(v) == 6 else None
    q = [(r, qs(r)) for r in rows]
    q = [(r, v) for r, v in q if v is not None]
    vals = sorted(v for _, v in q)
    mean = lambda xs: f"{sum(xs) / len(xs):.2f}" if xs else "--"
    med = vals[len(vals) // 2] if len(vals) % 2 else (vals[len(vals) // 2 - 1] + vals[len(vals) // 2]) / 2
    m.update({"nQacScored": len(vals), "qacLow": sum(v <= 3 for v in vals), "qacHigh": sum(v >= 5 for v in vals),
              "qacSix": sum(v == 6 for v in vals)})
    qm = {"qacMean": mean(vals), "qacMedian": f"{med:g}",
          "qacBench": mean([v for r, v in q if r["task"] == "BENCH"]), "qacEmp": mean([v for r, v in q if r["task"] == "EMPIRICAL"]),
          "qacMethod": mean([v for r, v in q if r["task"] not in ("BENCH", "EMPIRICAL")]),
          "qacArt": mean([v for r, v in q if r["artefacts"] == "yes"]), "qacReal": mean([v for r, v in q if r["eval_primary"] in REAL]),
          "qacNoReal": mean([v for r, v in q if r["eval_primary"] not in REAL]),
          "qacDeployed": mean([v for r, v in q if r["eval_primary"] == "deployed"]),
          "qacTestbed": mean([v for r, v in q if r["eval_primary"] == "testbed"])}
    m.update({k + "Pct": round(100 * v / n) for k, v in list(m.items()) if k != "nCorpus"})  # share of the corpus, in %
    m.update(qm)  # strings, no percentage
    for p in PAR:  # share of studies within each paradigm whose strongest setting is real production / deployed
        sub = [r for r in rows if r["paradigm"] == p]
        m["pReal" + roman[p]] = round(100 * sum(r["eval_primary"] in REAL for r in sub) / len(sub)) if sub else 0
        m["pDeployed" + roman[p]] = round(100 * sum(r["eval_primary"] == "deployed" for r in sub) / len(sub)) if sub else 0
    return m


def main():
    rows = load()
    n = len(rows)
    pct = lambda k: f"{k} ({100 * k / n:.0f}%)"
    out = [f"# Corpus facts for Sections 4, 5 and 7 (n = {n} included studies)",
           "", "Generated by `scripts/make_corpus_facts.py`. Use the macros in numbers.tex for every count.", ""]
    # paradigm x task
    out += ["## Paradigm x task", "", "| Paradigm | " + " | ".join(TASK) + " | Total |", "|---" * (len(TASK) + 2) + "|"]
    for p in PAR:
        c = [sum(r["paradigm"] == p and r["task"] == t for r in rows) for t in TASK]
        out.append(f"| {p} | " + " | ".join(map(str, c)) + f" | {sum(c)} |")
    out += ["", "## Year x paradigm", "", "| Year | " + " | ".join(PAR) + " | Total |", "|---" * (len(PAR) + 2) + "|"]
    for y in sorted({r["year"] for r in rows}):
        c = [sum(r["year"] == y and r["paradigm"] == p for r in rows) for p in PAR]
        out.append(f"| {y} | " + " | ".join(map(str, c)) + f" | {sum(c)} |")
    out += ["", "## Domains: " + ", ".join(f"{k} {v}" for k, v in Counter(r['domain'] for r in rows).most_common()),
            f"Multi-agent: {pct(sum(r['multi_agent'] == 'yes' for r in rows))}", ""]
    out += ["## Modalities", ""] + [f"- {MOD[k]}: {pct(sum(k in r['mods'] for r in rows))}" for k in MOD]
    out += [f"- L+M+T together: {pct(sum({'L','M','T'} <= r['mods'] for r in rows))}",
            f"- unimodal: {pct(sum(len(r['mods']) == 1 for r in rows))}; tickets only: {pct(sum(r['mods'] == {'K'} for r in rows))}",
            "- number of modalities per study: " + ", ".join(f"{k}: {v}" for k, v in sorted(Counter(len(r['mods']) for r in rows).items())), ""]
    out += ["## Modalities by paradigm (share of studies in the paradigm using each)", "", "| Paradigm | n | " + " | ".join(MOD) + " |", "|---" * (len(MOD) + 2) + "|"]
    for p in PAR:
        sub = [r for r in rows if r["paradigm"] == p]
        if sub:
            out.append(f"| {p} | {len(sub)} | " + " | ".join(f"{100*sum(k in r['mods'] for r in sub)/len(sub):.0f}%" for k in MOD) + " |")
    out += ["", "## External knowledge", ""] + [f"- {k}: {pct(sum(k in r['know'] for r in rows))}" for k in KNOW]
    out += [f"- none: {pct(sum(not r['know'] for r in rows))}", ""]
    out += ["## Knowledge by paradigm", "", "| Paradigm | n | " + " | ".join(KNOW) + " |", "|---" * (len(KNOW) + 2) + "|"]
    for p in PAR:
        sub = [r for r in rows if r["paradigm"] == p]
        if sub:
            out.append(f"| {p} | {len(sub)} | " + " | ".join(f"{100*sum(k in r['know'] for r in sub)/len(sub):.0f}%" for k in KNOW) + " |")
    out += ["", "## Base LLM families (a study can use several)", ""] + \
           [f"- {f}: {pct(sum(f in r['fams'] for r in rows))}" for f in LLM_FAM] + \
           [f"- not stated / unrecognised: {pct(sum(not r['fams'] for r in rows))}", ""]
    out += ["## Per-paradigm study lists (bibkey | year | task | modalities | knowledge | LLMs | headline | notes)", ""]
    for p in PAR:
        out += [f"### {p}", ""]
        for r in sorted((r for r in rows if r["paradigm"] == p), key=lambda r: (r["task"], r["year"], r["bibkey"])):
            out.append(f"- `{r['bibkey']}` | {r['year']} | {r['task']} | {r['modalities']} | {r['knowledge']} | {r['llms'][:60]} | "
                       f"{r['headline_result'][:160]} | {r['notes'][:200]}")
        out.append("")
    (ROOT / "paper" / "notes" / "corpus_facts.md").write_text("\n".join(out) + "\n", encoding="utf-8")

    # LaTeX table paradigm x task
    t = ["% Generated by scripts/make_corpus_facts.py from the extraction table. Do not edit by hand.",
         "\\begin{table}[!htbp]", "\\centering",
         "\\caption{Included studies by architectural paradigm and operational task (n = \\nCorpus).}",
         "\\label{tab:taxmatrix}", "\\footnotesize\\setlength{\\tabcolsep}{4pt}", "\\begin{tabular}{l" + "r" * (len(TASK) + 1) + "}", "\\toprule",
         "Paradigm & " + " & ".join(TASK_NAME[x] for x in TASK) + " & Total \\\\", "\\midrule"]
    for p in PAR:
        c = [sum(r["paradigm"] == p and r["task"] == x for r in rows) for x in TASK]
        t.append(f"{PAR_NAME[p]} & " + " & ".join(str(v) if v else "--" for v in c) + f" & {sum(c)} \\\\")
    tot = [sum(r["task"] == x for r in rows) for x in TASK]
    t += ["\\midrule", "Total & " + " & ".join(map(str, tot)) + f" & {n} \\\\", "\\bottomrule", "\\end{tabular}", "\\end{table}"]
    (ROOT / "paper" / "tables" / "taxonomy_matrix.tex").write_text("\n".join(t) + "\n", encoding="utf-8")
    years = sorted({r["year"] for r in rows})
    y = ["% Generated by scripts/make_corpus_facts.py from the extraction table. Do not edit by hand.",
         "\\begin{table}[!htbp]", "\\centering", "\\caption{Included studies by publication year and architectural paradigm.}",
         "\\label{tab:yearparadigm}", "\\small", "\\resizebox{\\linewidth}{!}{%", "\\begin{tabular}{l" + "r" * (len(PAR) + 1) + "}", "\\toprule",
         "Year & " + " & ".join(PAR_NAME[p] for p in PAR) + " & Total \\\\", "\\midrule"]
    for yr in years:
        c = [sum(r["year"] == yr and r["paradigm"] == p for r in rows) for p in PAR]
        y.append(f"{yr}" + ("$^\\ast$" if yr == "2026" else "") + " & " + " & ".join(str(v) if v else "--" for v in c) + f" & {sum(c)} \\\\")
    y += ["\\bottomrule", "\\multicolumn{" + str(len(PAR) + 2) + "}{l}{\\footnotesize $^\\ast$ January--November 2026 (search date).}",
          "\\end{tabular}}", "\\end{table}"]
    (ROOT / "paper" / "tables" / "year_paradigm.tex").write_text("\n".join(y) + "\n", encoding="utf-8")
    # modalities and knowledge by paradigm (shares in %), for Section 5
    def share_table(label, caption, cols, key, names):
        L = ["% Generated by scripts/make_corpus_facts.py from the extraction table. Do not edit by hand.",
             "\\begin{table}[!htbp]", "\\centering", "\\caption{" + caption + "}", "\\label{" + label + "}", "\\small",
             "\\resizebox{\\linewidth}{!}{%", "\\begin{tabular}{lr" + "r" * len(cols) + "}", "\\toprule",
             "Paradigm & $n$ & " + " & ".join(names[c] for c in cols) + " \\\\", "\\midrule"]
        for p_ in PAR + ["ALL"]:
            sub = rows if p_ == "ALL" else [r for r in rows if r["paradigm"] == p_]
            if p_ == "ALL":
                L.append("\\midrule")
            L.append(("All studies" if p_ == "ALL" else PAR_NAME[p_]) + f" & {len(sub)} & " +
                     " & ".join(f"{round(100 * sum(c in r[key] for r in sub) / len(sub))}" for c in cols) + " \\\\")
        L += ["\\bottomrule", "\\end{tabular}}", "\\end{table}"]
        return "\n".join(L) + "\n"
    MODN = {"L": "Logs", "M": "Metrics", "T": "Traces", "K": "Tickets", "A": "Alerts", "C": "Code/config"}
    KNN = {"TOOLS": "Tools", "RAG": "Retrieval", "GRAPH": "Graph", "SOP": "SOP", "FT": "Fine-tuning", "MEMORY": "Memory", "CAUSAL": "Causal"}
    (ROOT / "paper" / "tables" / "modalities.tex").write_text(share_table(
        "tab:modalities", "Telemetry modalities by paradigm: share of studies using each modality (\\%).", list(MODN), "mods", MODN))
    (ROOT / "paper" / "tables" / "knowledge.tex").write_text(share_table(
        "tab:knowledge", "External knowledge and adaptation by paradigm: share of studies using each (\\%).", KNOW, "know", KNN))
    # task and paradigm x evaluation setting (strongest setting per study)
    e = ["% Generated by scripts/make_corpus_facts.py from the extraction table. Do not edit by hand.",
         "\\begin{table}[!htbp]", "\\centering",
         "\\caption{Included studies by task, paradigm and evaluation setting (n = \\nCorpus). Each study is counted once, "
         "under the strongest setting it reports (deployed $>$ production replay $>$ testbed $>$ benchmark $>$ demonstration; "
         "definitions in Section~\\ref{sec:fulltext}). Real: deployed or production replay, in \\% of the row.}",
         "\\label{tab:evalsetting}", "\\small\\setlength{\\tabcolsep}{5pt}", "\\resizebox{\\linewidth}{!}{%",
         "\\begin{tabular}{l" + "r" * (len(EVAL) + 2) + "}", "\\toprule",
         " & " + " & ".join(EVAL_NAME[x] for x in EVAL) + " & Total & Real (\\%) \\\\", "\\midrule"]
    def erow(label, sub):
        c = [sum(r["eval_primary"] == x for r in sub) for x in EVAL]
        real = round(100 * sum(r["eval_primary"] in REAL for r in sub) / len(sub)) if sub else 0
        return f"{label} & " + " & ".join(str(v) if v else "--" for v in c) + f" & {len(sub)} & {real} \\\\"
    e.append("\\multicolumn{" + str(len(EVAL) + 3) + "}{l}{\\textit{By task}} \\\\")
    e += [erow("\\quad " + TASK_NAME[x], [r for r in rows if r["task"] == x]) for x in TASK]
    e += ["\\midrule", "\\multicolumn{" + str(len(EVAL) + 3) + "}{l}{\\textit{By paradigm (studies with a method)}} \\\\"]
    e += [erow("\\quad " + PAR_NAME[p], [r for r in rows if r["paradigm"] == p]) for p in PAR if p != "NA"]
    e += ["\\midrule", erow("All studies", rows), "\\bottomrule", "\\end{tabular}}", "\\end{table}"]
    (ROOT / "paper" / "tables" / "eval_setting.tex").write_text("\n".join(e) + "\n", encoding="utf-8")
    print(f"{n} studies -> paper/notes/corpus_facts.md, "
          f"paper/tables/{{taxonomy_matrix,year_paradigm,modalities,knowledge,eval_setting}}.tex")


if __name__ == "__main__":
    main()
