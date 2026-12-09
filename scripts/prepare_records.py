"""Funnel steps 2–3: merge all raw exports, apply automatic filters, deduplicate.

Usage: python3 scripts/prepare_records.py
Reads : data/raw/scopus/*.csv, data/raw/wos/*.txt (tab-delimited, Full Record),
        data/raw/ieee/*.csv, data/raw/acm/*.bib, data/raw/arxiv/arxiv_*.csv
Writes: data/processed/records_merged.csv    every record from every source (identification)
        data/processed/records_dedup.csv     unique records, with the sources each was found in
        data/processed/records_screen.csv    records that go to title/abstract screening
        data/processed/auto_excluded.csv     records dropped by automatic filters, with reason code
        data/processed/prisma_counts.json    numbers for the PRISMA diagram
"""
import csv
import difflib
import json
import re
from collections import Counter
from pathlib import Path

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"

FIELDS = ["record_id", "source", "source_id", "title", "abstract", "authors", "year",
          "venue", "doc_type", "doi", "arxiv_id", "url", "keywords", "pages", "cited_by"]

# Document types that are never primary studies (proceedings front matter, editorials, errata).
AUTO_EXCLUDE_TYPES = {"Conference review": "AF1-proceedings-front-matter",
                      "Editorial": "AF2-editorial", "Erratum": "AF3-erratum",
                      "Retracted": "AF4-retracted", "Note": "AF2-editorial", "Letter": "AF2-editorial",
                      "Meeting abstract": "AF6-short-paper", "proceedings": "AF1-proceedings-front-matter"}
MIN_PAGES = 4  # posters / extended abstracts; applied only when page numbers are known
TITLE_SIM = 0.95  # near-duplicate threshold for normalized titles


def norm_title(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())


def norm_doi(d):
    d = d.strip().lower()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d)
    return "" if d.startswith("10.48550/arxiv") else d  # arXiv's own DOI is not a publication DOI


def load_scopus():
    rows = []
    for f in sorted((RAW / "scopus").glob("*.csv")):
        for r in csv.DictReader(f.open(encoding="utf-8-sig")):
            try:
                pages = int(r["Page end"]) - int(r["Page start"]) + 1
            except ValueError:
                pages = ""
            kw = "; ".join(x for x in (r["Author Keywords"], r["Index Keywords"]) if x)
            rows.append({"source": "scopus", "source_id": r["EID"], "title": r["Title"].strip(),
                         "abstract": r["Abstract"].strip(), "authors": r["Authors"], "year": r["Year"],
                         "venue": r["Conference name"] or r["Source title"], "doc_type": r["Document Type"],
                         "doi": r["DOI"], "arxiv_id": "", "url": r["Link"], "keywords": kw,
                         "pages": pages, "cited_by": r["Cited by"] or "0"})
    return rows


def load_arxiv():
    rows = []
    for f in sorted((RAW / "arxiv").glob("arxiv_*.csv")):
        for r in csv.DictReader(f.open(encoding="utf-8")):
            rows.append({"source": "arxiv", "source_id": r["arxiv_id"], "title": r["title"],
                         "abstract": r["abstract"], "authors": r["authors"], "year": r["published"][:4],
                         "venue": r["journal_ref"] or "arXiv", "doc_type": "Preprint", "doi": r["doi"],
                         "arxiv_id": r["arxiv_id"], "url": r["url"], "keywords": r["categories"],
                         "pages": "", "cited_by": ""})
    return rows


def _pages(start, end):
    try:
        return int(end) - int(start) + 1
    except (ValueError, TypeError):
        return ""


def _read_text(f):
    raw = f.read_bytes()
    for enc in ("utf-8-sig", "utf-16"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            pass
    return raw.decode("latin-1")


WOS_TYPE_MAP = {"Editorial Material": "Editorial", "Correction": "Erratum",
                "Meeting Abstract": "Meeting abstract", "Retracted Publication": "Retracted",
                "Letter": "Letter", "Note": "Note"}


def load_wos():
    """Web of Science 'Tab delimited file', Full Record (two-letter field tags)."""
    rows = []
    for f in sorted((RAW / "wos").glob("*.txt")):
        lines = _read_text(f).splitlines()
        for r in csv.DictReader(lines, delimiter="\t", quoting=csv.QUOTE_NONE):
            if not r.get("TI"):
                continue
            dt = (r.get("DT") or "").split(";")[0].strip()
            rows.append({"source": "wos", "source_id": r.get("UT", ""), "title": r["TI"].strip(),
                         "abstract": (r.get("AB") or "").strip(), "authors": r.get("AU", ""),
                         "year": (r.get("PY") or r.get("EA", "")[-4:]).strip(),
                         "venue": r.get("CT") or r.get("SO", ""), "doc_type": WOS_TYPE_MAP.get(dt, dt),
                         "doi": r.get("DI", ""), "arxiv_id": "", "url": "",
                         "keywords": "; ".join(x for x in (r.get("DE", ""), r.get("ID", "")) if x),
                         "pages": _pages(r.get("BP"), r.get("EP")), "cited_by": r.get("TC", "")})
    return rows


def load_ieee():
    """IEEE Xplore CSV export."""
    rows = []
    for f in sorted((RAW / "ieee").glob("*.csv")):
        for r in csv.DictReader(_read_text(f).splitlines()):
            if not r.get("Document Title"):
                continue
            kw = "; ".join(x for x in (r.get("Author Keywords", ""), r.get("IEEE Terms", "")) if x)
            rows.append({"source": "ieee", "source_id": r.get("DOI") or r.get("PDF Link", "") or r["Document Title"],
                         "title": r["Document Title"].strip(), "abstract": (r.get("Abstract") or "").strip(),
                         "authors": r.get("Authors", ""), "year": r.get("Publication Year", ""),
                         "venue": r.get("Publication Title", ""), "doc_type": r.get("Document Identifier", ""),
                         "doi": r.get("DOI", ""), "arxiv_id": "", "url": r.get("PDF Link", ""), "keywords": kw,
                         "pages": _pages(r.get("Start Page"), r.get("End Page")),
                         "cited_by": r.get("Article Citation Count", "")})
    return rows


def parse_bibtex(text):
    """Minimal BibTeX parser (brace-balanced values); enough for ACM DL exports."""
    entries, i = [], 0
    while (at := text.find("@", i)) != -1:
        brace = text.find("{", at)
        if brace == -1:
            break
        etype = text[at + 1:brace].strip().lower()
        depth, j = 0, brace
        while j < len(text):
            depth += {"{": 1, "}": -1}.get(text[j], 0)
            if depth == 0:
                break
            j += 1
        body, i = text[brace + 1:j], j + 1
        key, _, rest = body.partition(",")
        fields, k = {"ENTRYTYPE": etype, "ID": key.strip()}, 0
        while k < len(rest):
            m = re.match(r"\s*,?\s*([A-Za-z_-]+)\s*=\s*", rest[k:])
            if not m:
                break
            name, k = m.group(1).lower(), k + m.end()
            if rest[k] == "{":
                depth, start = 0, k
                while k < len(rest):
                    depth += {"{": 1, "}": -1}.get(rest[k], 0)
                    k += 1
                    if depth == 0:
                        break
                val = rest[start + 1:k - 1]
            elif rest[k] == '"':
                end = rest.find('"', k + 1)
                val, k = rest[k + 1:end], end + 1
            else:
                m2 = re.match(r"[^,]*", rest[k:])
                val, k = m2.group(0), k + m2.end()
            fields[name] = " ".join(val.replace("{", "").replace("}", "").split())
        entries.append(fields)
    return entries


def load_acm():
    """ACM Digital Library BibTeX export."""
    rows = []
    for f in sorted((RAW / "acm").glob("*.bib")):
        for e in parse_bibtex(_read_text(f)):
            if not e.get("title"):
                continue
            pages = e.get("numpages", "")
            if not pages and "--" in e.get("pages", ""):
                pages = _pages(*e["pages"].split("--", 1))
            rows.append({"source": "acm", "source_id": e.get("doi") or e["ID"], "title": e["title"],
                         "abstract": e.get("abstract", ""), "authors": e.get("author", ""),
                         "year": e.get("year", ""), "venue": e.get("booktitle") or e.get("journal", ""),
                         "doc_type": e["ENTRYTYPE"], "doi": e.get("doi", ""), "arxiv_id": "",
                         "url": e.get("url", ""), "keywords": e.get("keywords", ""),
                         "pages": int(pages) if str(pages).isdigit() else "", "cited_by": ""})
    return rows


def write(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def dedup(records):
    """Scopus records come first, so a peer-reviewed version is kept over its preprint."""
    kept, by_doi, by_title = [], {}, {}
    dup_log = Counter()
    for r in records:
        doi, nt = norm_doi(r["doi"]), norm_title(r["title"])
        match = by_doi.get(doi) if doi else None
        how = "doi"
        if match is None:
            match, how = by_title.get(nt), "title"
        if match is None:  # near-duplicate titles (punctuation, subtitle tweaks)
            for k in kept:
                kt = norm_title(k["title"])
                if abs(len(kt) - len(nt)) < 15 and difflib.SequenceMatcher(None, kt, nt).ratio() >= TITLE_SIM:
                    match, how = k, "fuzzy-title"
                    break
        if match is not None:
            match["found_in"] += f"; {r['source']}:{r['source_id']}"
            if not match["arxiv_id"] and r["arxiv_id"]:
                match["arxiv_id"] = r["arxiv_id"]
            if not match["abstract"] and r["abstract"]:
                match["abstract"] = r["abstract"]
            dup_log[f"{r['source']}->{match['source']} by {how}"] += 1
            continue
        r["found_in"] = f"{r['source']}:{r['source_id']}"
        kept.append(r)
        if doi:
            by_doi[doi] = r
        by_title[nt] = r
    return kept, dup_log


def auto_filter(records):
    keep, drop = [], []
    for r in records:
        reason = AUTO_EXCLUDE_TYPES.get(r["doc_type"])
        if not reason and r["abstract"].strip() in ("", "[No abstract available]"):
            reason = "AF5-no-abstract"
        if not reason and r["pages"] != "" and 0 < int(r["pages"]) < MIN_PAGES:
            reason = "AF6-short-paper"
        if not reason and not ("2022" <= r["year"] <= "2026"):
            reason = "AF7-out-of-window"
        (drop if reason else keep).append({**r, "auto_reason": reason or ""})
    return keep, drop


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # Order matters for dedup: peer-reviewed databases first, preprints last,
    # so the published version of a paper is the one kept.
    sources = {"scopus": load_scopus(), "wos": load_wos(), "ieee": load_ieee(),
               "acm": load_acm(), "arxiv": load_arxiv()}
    merged = [r for rows in sources.values() for r in rows]
    for r in merged:  # stable id: does not change when another database is added
        r["record_id"] = f"{r['source']}:{r['source_id']}"
    write(OUT / "records_merged.csv", merged, FIELDS)

    # Automatic filters first, so proceedings front matter is not counted as "duplicates".
    eligible, drop = auto_filter([dict(r) for r in merged])
    write(OUT / "auto_excluded.csv", drop, FIELDS + ["auto_reason"])

    keep, dup_log = dedup(eligible)
    write(OUT / "records_dedup.csv", keep, FIELDS + ["found_in"])
    write(OUT / "records_screen.csv", keep, FIELDS + ["found_in"])

    counts = {
        "identification": {**{k: len(v) for k, v in sources.items()}, "total": len(merged)},
        "auto_excluded": len(drop),
        "auto_excluded_detail": dict(Counter(r["auto_reason"] for r in drop)),
        "duplicates_removed": len(eligible) - len(keep),
        "duplicates_detail": dict(dup_log),
        "to_title_abstract_screening": len(keep),
    }
    path = OUT / "prisma_counts.json"
    old = json.loads(path.read_text()) if path.exists() else {}
    old.update(counts)
    path.write_text(json.dumps(old, indent=2, ensure_ascii=False))
    print(json.dumps(counts, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
