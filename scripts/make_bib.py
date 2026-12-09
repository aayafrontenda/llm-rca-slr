"""Build paper/refs.bib from database-export metadata (no references are typed by hand or from memory).

Usage: python3 scripts/make_bib.py
Includes every record Claude kept at title/abstract screening (INCLUDE/UNSURE) and every SECONDARY study.
Corrections checked against the paper or another export are in data/processed/bib_fixes.csv (with their source).
Writes paper/refs.bib and data/processed/bib_keys.csv (record_id -> BibTeX key), so tables can cite by key.
Entries still need checking against the final corpus after full-text screening.
"""
import csv
import json
import re
import unicodedata
from pathlib import Path

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"

STOP = {"a", "an", "the", "on", "of", "for", "towards", "toward", "to", "in", "and", "with", "via", "is", "are", "can"}


def ascii_(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def latex_escape(s):
    s = s.replace("\\", " ").replace("{", "").replace("}", "")
    for ch in "&%$#_":
        s = s.replace(ch, "\\" + ch)
    return s.replace("~", "\\textasciitilde{}").replace("^", "\\^{}")


def authors_bib(raw, source):
    raw = raw.strip()
    if not raw:
        return ""
    if source in ("scopus", "wos", "ieee", "arxiv"):
        parts = [p.strip() for p in re.split(r";", raw) if p.strip()]
    else:  # acm bibtex already "A and B"
        parts = [p.strip() for p in raw.split(" and ")]
    out = []
    for p in parts:
        if "," in p:
            out.append(p)
        else:
            m = re.match(r"^(.*\S)\s+((?:[A-Z]\.-?\s?)+)$", p)  # Scopus style "Chen Y.-H."
            if m:
                out.append(f"{m.group(1)}, {m.group(2).strip()}")
            else:
                bits = p.split()
                out.append(f"{bits[-1]}, {' '.join(bits[:-1])}" if len(bits) > 1 else p)
    return " and ".join(out)


def make_key(author_bib, year, title, used):
    first = author_bib.split(" and ")[0].split(",")[0] if author_bib else "anon"
    first = re.sub(r"[^A-Za-z]", "", ascii_(first)).lower() or "anon"
    word = next((w for w in re.findall(r"[A-Za-z0-9]+", ascii_(title).lower()) if w not in STOP), "x")
    base = key = f"{first}{year}{word}"
    i = 1
    while key in used:
        key = f"{base}{chr(ord('a') + i)}"
        i += 1
    used.add(key)
    return key


ACCENT = {"\u0308": '"', "\u0301": "'", "\u0300": "`", "\u0302": "^", "\u0303": "~", "\u030c": "v", "\u0327": "c",
          "\u0306": "u", "\u0307": ".", "\u030b": "H", "\u0328": "k"}


def tex_letter(ch):
    """A non-ASCII letter as a LaTeX accent command in braces, e.g. Ö -> {\\"O}; BibTeX treats it as one letter."""
    d = unicodedata.normalize("NFD", ch)
    if len(d) == 2 and d[0].isascii() and d[1] in ACCENT:
        cmd = ACCENT[d[1]]
        return "{\\" + cmd + ("{" + d[0] + "}" if cmd.isalpha() else d[0]) + "}"
    return "{" + ch + "}"


def brace_initials(authors):
    """BibTeX abbreviates given names byte by byte, which splits a non-ASCII first letter ("Önder" -> broken byte in
    the .bbl). Bracing the letter ("{Ö}nder") makes BibTeX keep it whole."""
    out = []
    for a in authors.split(" and "):
        if "," in a:
            last, first = a.split(",", 1)
            first = re.sub(r"(^|[\s.-])([^\x00-\x7F])", lambda m: m.group(1) + tex_letter(m.group(2)), first)
            a = f"{last},{first}"
        out.append(a)
    return " and ".join(out)


def render(etype, key, f):
    if f.get("author"):
        f = dict(f, author=brace_initials(f["author"]))
    body = ",\n".join(f"  {k} = {{{v}}}" for k, v in f.items() if v)
    return f"@{etype}{{{key},\n{body}\n}}\n"


CONF_WORDS = ("proceedings", "conference", "workshop", "symposium", "anais", "companion", "seminário", "simpósio")
VENUE_FULL = {"Proc. VLDB Endow.": "Proceedings of the VLDB Endowment", "Cybersecur.": "Cybersecurity"}


def other_methods(used):
    """Studies included through citation searching (s2:) and preprint repositories (other:).
    Authors: data/processed/snowball/meta/s2_authors_resolved.csv (resolve_s2_authors.py) and preprints_meta.csv;
    venue, DOI and arXiv id: Semantic Scholar. An arXiv DOI is cited as an arXiv preprint, whatever venue
    Semantic Scholar names, unless the paper itself states the venue (note)."""
    meta = PROC / "snowball" / "meta"
    s2 = {f"s2:{p['paperId']}": p for p in json.loads((meta / "s2_included_meta.json").read_text(encoding="utf-8"))}
    auth = {r["record_id"]: r["authors"] for r in csv.DictReader((meta / "s2_authors_resolved.csv").open(encoding="utf-8"))}
    pre = {r["record_id"]: r for r in csv.DictReader((meta / "preprints_meta.csv").open(encoding="utf-8"))}
    notes = {"s2:ed460554": "Published as a conference paper at ICLR 2026"}  # stated on the paper's first page
    titles = {"s2:ab991cd3": "AOI: Context-Aware Multi-Agent Operations with Dynamic Scheduling and Hierarchical "
                             "Memory Compression"}  # as printed on the paper (Semantic Scholar has "via")
    rows = [r for r in csv.DictReader((PROC / "extraction.csv").open(encoding="utf-8"))
            if r["ft_decision"] == "INCLUDE" and r["record_id"].startswith(("s2:", "other:"))]
    entries, keys = [], []
    for r in sorted(rows, key=lambda r: (r["year"], r["title"])):
        rid = r["record_id"]
        if rid in s2:
            p, a = s2[rid], auth[rid]
        else:
            p, a = None, pre[rid]["authors"]
        a = " and ".join(x.strip() for x in a.split(";"))
        key = make_key(a, r["year"], r["title"], used)
        keys.append((rid, key, "INCLUDE", "IC"))
        title = next((v for k, v in titles.items() if rid.startswith(k)), p["title"] if p else r["title"])
        f = {"author": a, "title": "{" + latex_escape(title) + "}", "year": r["year"]}
        if p is None:  # preprint repository
            etype = "misc"
            f["howpublished"] = f"{pre[rid]['repository']} preprint"
            f["doi"] = pre[rid]["doi"]
            f["note"] = pre[rid]["note"]
            entries.append(render(etype, key, f))
            continue
        ids = p["externalIds"] or {}
        doi = ids.get("DOI", "")
        journal = (p.get("journal") or {}).get("name") or ""
        venue = journal if journal and journal != "ArXiv" and len(journal) >= len(p.get("venue") or "") else p.get("venue") or journal
        venue = VENUE_FULL.get(venue, venue)
        if not doi or doi.lower().startswith("10.48550/arxiv"):
            etype = "misc"
            f["howpublished"] = f"arXiv preprint arXiv:{ids['ArXiv']}"
            f["eprint"], f["archiveprefix"] = ids["ArXiv"], "arXiv"
            f["note"] = next((v for k, v in notes.items() if rid.startswith(k)), "")
        elif venue != "Proceedings of the VLDB Endowment" and any(w in venue.lower() for w in CONF_WORDS) or "Conference" in (p.get("publicationTypes") or []):
            etype = "inproceedings"
            f["booktitle"] = latex_escape(venue)
            f["doi"] = doi
        else:
            etype = "article"
            f["journal"] = latex_escape(venue)
            j = p.get("journal") or {}
            f["volume"] = (j.get("volume") or "").strip()
            f["pages"] = (j.get("pages") or "").strip().replace("-", "--")
            f["doi"] = doi
        entries.append(render(etype, key, f))
    return entries, keys


def main():
    merged = {r["record_id"]: r for r in csv.DictReader((PROC / "records_merged.csv").open())}
    screen = list(csv.DictReader((PROC / "screen_llm.csv").open()))
    keep = [r for r in screen if r["decision"] in ("INCLUDE", "UNSURE") or r["code"] == "SECONDARY"]
    fixes = {}
    for fx in csv.DictReader((PROC / "bib_fixes.csv").open(encoding="utf-8")):  # each with its source
        fixes.setdefault(fx["record_id"], []).append(fx)
    used, entries, keys = set(), [], []
    for s in sorted(keep, key=lambda r: (r["year"], r["title"])):
        m = merged[s["record_id"]]
        src = m["source"]
        auth = authors_bib(m["authors"], src)
        key = make_key(auth, m["year"], m["title"], used)
        keys.append((s["record_id"], key, s["decision"], s["code"]))
        f = {"author": auth, "title": "{" + latex_escape(m["title"]) + "}", "year": m["year"]}
        if src == "arxiv" and not m["venue"].strip() or m["venue"] == "arXiv":
            etype = "misc"
            f["howpublished"] = f"arXiv preprint arXiv:{m['arxiv_id']}"
            f["eprint"], f["archiveprefix"] = m["arxiv_id"], "arXiv"
        elif m["doc_type"].lower() in ("article", "review", "journal article") or "transactions" in m["venue"].lower() or "journal" in m["venue"].lower():
            etype = "article"
            f["journal"] = latex_escape(m["venue"])
        else:
            etype = "inproceedings"
            f["booktitle"] = latex_escape(m["venue"])
        if m["doi"].strip():
            f["doi"] = m["doi"].strip()
        for fix in fixes.get(s["record_id"], []):  # checked corrections, applied after the key so keys stay stable
            if fix["field"] == "type":
                etype = fix["value"]
            else:
                f[fix["field"]] = fix["value"]
        entries.append(render(etype, key, f))
    other_entries, other_keys = other_methods(used)
    entries += other_entries
    keys += other_keys
    (ROOT / "paper").mkdir(exist_ok=True)
    header = ("% Generated by scripts/make_bib.py from database exports (Scopus, WoS, IEEE Xplore, ACM DL, arXiv),\n"
              "% and, for studies from other methods, Semantic Scholar metadata and the papers' first pages.\n"
              "% Do not add references from memory; add them through the export data or check each one by hand.\n\n")
    (ROOT / "paper" / "refs.bib").write_text(header + "\n".join(entries), encoding="utf-8")
    with (PROC / "bib_keys.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["record_id", "bibkey", "decision", "code"])
        w.writerows(keys)
    print(f"{len(entries)} entries -> paper/refs.bib")


if __name__ == "__main__":
    main()
