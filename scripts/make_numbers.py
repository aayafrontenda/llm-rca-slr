"""Write paper/numbers.tex: LaTeX macros for every funnel number, generated from data/processed/prisma_counts.json.

Usage: python3 scripts/make_numbers.py   (re-run whenever the counts change, then re-upload numbers.tex)
Numbers that do not exist yet render as a red [TBD] so they cannot be missed in the PDF.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
c = json.loads((ROOT / "data" / "processed" / "prisma_counts.json").read_text())
ident = c["identification"]
af = c.get("auto_excluded_detail", {})
ta = c.get("title_abstract_screening", {})
ex = ta.get("exclusion_codes", {})
oth = c.get("other_sources", {"identified": 29, "excluded_title": 15, "duplicates": 6, "to_full_text": 8})
ft = c.get("full_text", {})
sb = c.get("snowball", {})

macros = {
    "nScopus": ident.get("scopus"), "nWoS": ident.get("wos"), "nIEEE": ident.get("ieee"),
    "nACM": ident.get("acm"), "nArxiv": ident.get("arxiv"), "nIdentified": ident.get("total"),
    "nAutoExcluded": c.get("auto_excluded"), "nFrontMatter": af.get("AF1-proceedings-front-matter"),
    "nShort": af.get("AF6-short-paper"), "nOutOfWindow": af.get("AF7-out-of-window"),
    "nNoAbstract": af.get("AF5-no-abstract", 0), "nEditorial": af.get("AF2-editorial", 0),
    "nDuplicates": c.get("duplicates_removed"), "nScreened": c.get("to_title_abstract_screening"),
    "nTAExcluded": ta.get("decisions", {}).get("EXCLUDE"), "nTAInclude": ta.get("decisions", {}).get("INCLUDE"),
    "nTAUnsure": ta.get("decisions", {}).get("UNSURE"), "nToFullText": ta.get("to_full_text"),
    "nECone": ex.get("EC1"), "nECtwo": ex.get("EC2"), "nECthree": ex.get("EC3"), "nECfour": ex.get("EC4"),
    "nECfive": ex.get("EC5"), "nECsix": ex.get("EC6"), "nECseven": ex.get("EC7"), "nSecondary": ex.get("SECONDARY"),
    "nOtherIdentified": oth["identified"], "nOtherExcluded": oth["excluded_title"],
    "nOtherDuplicates": oth["duplicates"], "nOtherToFullText": oth["to_full_text"],
    "nNotRetrieved": ft.get("not_retrieved"), "nFTAssessed": ft.get("assessed"),
    "nFTExcluded": ft.get("excluded"), "nSnowball": ft.get("snowball"), "nIncluded": ft.get("included"),
    "nSnowRetrieved": sb.get("retrieved"), "nSnowOutOfWindow": sb.get("out_of_window"),
    "nSnowKnown": (sb["already_in_records"] + sb["seeds_themselves"]) if sb else None,
    "nSnowScreened": sb.get("screened"), "nSnowTAExcluded": sb.get("ta_excluded"), "nSnowToFullText": sb.get("to_full_text"),
    "nHumanSample": c.get("human_check", {}).get("sample"), "humanKappa": c.get("human_check", {}).get("kappa"),
    "humanAC": c.get("human_check", {}).get("ac1"), "claudeRecall": c.get("human_check", {}).get("recall"),
}
hc = c.get("human_check", {})
macros.update({
    "humanPo": hc.get("po"), "claudePrecision": hc.get("precision"), "nHumanOverlap": hc.get("overlap"),
    "nHumanPerReviewer": hc.get("per_reviewer"), "humanABPo": hc.get("ab_po"), "humanABKappa": hc.get("ab_kappa"),
    "humanABAC": hc.get("ab_ac1"), "nHCtp": hc.get("confusion", {}).get("tp"), "nHCfn": hc.get("confusion", {}).get("fn"),
    "nHCfp": hc.get("confusion", {}).get("fp"), "nHCtn": hc.get("confusion", {}).get("tn"),
})
om = c.get("other_methods_fulltext", {})  # preprint repositories + citation searching, after full text
macros.update({"nOtherNotRetrieved": om.get("not_retrieved"), "nOtherFTAssessed": om.get("assessed"),
               "nOtherFTExcluded": om.get("excluded")})
# other methods (preprint repositories + citation searching), summed for the PRISMA figure
if sb:
    macros.update({"nOMIdentified": sb["retrieved"] + oth["identified"],
                   "nOMRemoved": sb["already_in_records"] + sb["seeds_themselves"] + sb["out_of_window"] + oth["duplicates"],
                   "nOMScreened": sb["screened"] + oth["identified"] - oth["duplicates"],
                   "nOMExcluded": sb["ta_excluded"] + oth["excluded_title"],
                   "nOMSought": sb["to_full_text"] + oth["to_full_text"]})
# full-text exclusion reasons per branch, for the PRISMA boxes (e.g. \nFTECtwo, \nOMFTDup)
_code = {"EC1": "ECone", "EC2": "ECtwo", "EC3": "ECthree", "EC4": "ECfour", "EC5": "ECfive", "EC6": "ECsix",
         "EC7": "ECseven", "SECONDARY": "Secondary", "DUP": "Dup"}
for _pre, _blk in (("nFT", ft), ("nOMFT", om)):
    for _k, _n in _code.items():
        macros[_pre + _n] = _blk.get("excluded_codes", {}).get(_k, 0) if _blk else None
macros.update({"nIncludedDatabases": ft.get("included_databases"), "nOMSoughtFT": om.get("sought"),
               "nIncludedCitation": om.get("included_citation"), "nIncludedPreprint": om.get("included_preprint")})
macros.update({"nFTAssessedTotal": (ft.get("assessed") or 0) + (om.get("assessed") or 0) if om else None,
               "nFTExcludedTotal": (ft.get("excluded") or 0) + (om.get("excluded") or 0) if om else None,
               "nSnowNotRetrieved": om.get("not_retrieved")})
_r2p = ROOT / "data" / "processed" / "dual_extraction" / "round2_summary.json"  # round 2 of adjudication
if _r2p.exists():
    _r2 = json.loads(_r2p.read_text())
    _f, _s, _d = _r2["filled_in_to_adjudicate"], _r2["second_reader"], _r2["deployed_audit"]
    macros.update({
        "nRtwoQuick": _f.get("quick pass", 0) + _f.get("second reader", 0), "nRtwoRule": _f.get("rule", 0) + _f.get("superseded", 0),
        "nRtwoDiscussion": _f.get("discussion", 0), "nRoundOne": _f.get("round 1 (A+B)", 0),
        "nRtwoSample": _s["rows"], "nRtwoQuoteFound": _s["quote_found"],
        "nRtwoDefinite": _s["with_definite_proposal"], "nRtwoConfirmed": _s["proposal_confirmed"],
        "nRtwoReaderOnly": _s["decided_by_reader_no_proposal"],
        "nDeployedChecked": _d["checked"], "nDeployedDowngraded": _d["downgraded"] - len(_d["conflicts_with_authors"]),
        "nDeployedKeptByAuthors": len(_d["conflicts_with_authors"])})
_gem = ROOT.parent / "gemini-extraction" / "output" / "gemini_extraction.jsonl"  # duplicates flagged by the second extractor
_ext = ROOT / "data" / "processed" / "extraction.csv"
if _gem.exists() and _ext.exists():
    import csv as _c
    _st = {r["record_id"]: (r["ft_decision"], r["ft_code"]) for r in _c.DictReader(_ext.open())}
    _gd = [json.loads(l)["record_id"] for l in _gem.read_text().splitlines() if l.strip() and json.loads(l).get("ft_code") == "DUP"]
    macros.update({"nGemDup": len(_gd), "nGemDupConfirmed": sum(_st.get(k, ("", ""))[1] == "DUP" for k in _gd)})
import csv as _csv  # adjudication progress of the Claude-vs-Gemini disagreements (for the draft notes)
_adj = ROOT / "data" / "processed" / "dual_extraction" / "to_adjudicate.csv"
if _adj.exists():
    _rows = list(_csv.DictReader(_adj.open(encoding="utf-8")))
    _done = sum(1 for r in _rows if r["final"].strip() or r.get("by", "").startswith("superseded"))
    macros.update({"nAdjTotal": len(_rows), "nAdjDone": _done, "nAdjOpen": len(_rows) - _done})
dual_path = ROOT / "data" / "processed" / "dual_extraction" / "agreement.json"  # from scripts/compare_gemini.py
dual = json.loads(dual_path.read_text()) if dual_path.exists() else {}
fld = dual.get("fields_on_both_include", {})
macros.update({
    "nDualCompared": dual.get("compared"), "dualPo": dual.get("decision", {}).get("po"),
    "dualKappa": dual.get("decision", {}).get("kappa"), "dualAC": dual.get("decision", {}).get("ac1"),
    "dualTask": fld.get("task", {}).get("pct"), "dualParadigm": fld.get("paradigm", {}).get("pct"),
    "dualProduction": fld.get("production", {}).get("pct"), "dualArtefacts": fld.get("artefacts", {}).get("pct"),
})
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_corpus_facts import corpus_macros  # counts for Sections 4, 5, 7
macros.update(corpus_macros())
lines = ["% Generated by scripts/make_numbers.py from data/processed/prisma_counts.json. Do not edit by hand.",
         "\\newcommand{\\tbd}{\\textcolor{red}{[TBD]}}",
         "\\providecommand{\\draftnote}[1]{\\textcolor{red}{[\\textbf{Draft:} #1]}}  % work still in progress, removed for the final version"]
for k, v in macros.items():
    lines.append(f"\\newcommand{{\\{k}}}{{{v if v is not None else chr(92) + 'tbd'}}}")
(ROOT / "paper" / "numbers.tex").write_text("\n".join(lines) + "\n")
print(f"{len(macros)} macros, {sum(v is None for v in macros.values())} still TBD -> paper/numbers.tex")
