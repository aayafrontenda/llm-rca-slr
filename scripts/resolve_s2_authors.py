"""Author lists for the studies found by citation searching, checked against the papers' first pages.

Usage: python3 scripts/resolve_s2_authors.py   (then make_bib.py)
Reads : data/processed/snowball/meta/s2_included_meta.json   Semantic Scholar batch API (title, venue, authors, ids)
        data/processed/snowball/meta/s2_author_fixes.csv      names where Semantic Scholar differs from the paper
        data/fulltext/txt/s2_<id>.txt                         first page of the full text (local only, not published)
Writes: data/processed/snowball/meta/s2_authors_resolved.csv  record_id, authors as "Last, First; ...", check
Semantic Scholar writes many Chinese given names with a hyphen ("Yong-Qian Sun") where the paper has "Yongqian Sun";
the form printed in the paper is used when it is found on the first page.
"""
import csv
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
META = ROOT / "data" / "processed" / "snowball" / "meta"
TXT = ROOT / "data" / "fulltext" / "txt"
PARTICLES = {"de", "da", "dos", "das", "do", "van", "von", "der", "del", "la", "le"}
# surnames of two words, as printed in the papers
TWO_WORD = {"Toro Isaza", "Esteve Rothenberg", "El Assadi", "Aharon Asher", "Do Carmo", "Santos Souza", "Egert Berg"}


def norm(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())


def last_first(name):
    bits = name.split()
    if len(bits) == 1:
        return name  # mononym, e.g. "Bhavya"
    i = len(bits) - 1
    if " ".join(bits[-2:]) in TWO_WORD:
        i = len(bits) - 2
    while i > 1 and bits[i - 1].lower() in PARTICLES:  # "Ariel Goes de Castro" -> "de Castro, Ariel Goes"
        i -= 1
    return f"{' '.join(bits[i:])}, {' '.join(bits[:i])}"


def main():
    fixes = {(r["paper_id_prefix"], r["s2_name"]): r["pdf_name"].split(";")
             for r in csv.DictReader((META / "s2_author_fixes.csv").open(encoding="utf-8"))}
    out = []
    for p in json.loads((META / "s2_included_meta.json").read_text(encoding="utf-8")):
        pid = p["paperId"]
        txt = TXT / f"s2_{pid}.txt"
        head = norm(txt.read_text(encoding="utf-8", errors="ignore")[:6000]) if txt.exists() else ""
        names, checks = [], []
        for a in p["authors"]:
            s2 = a["name"]
            if (pid[:8], s2) in fixes:
                names += fixes[(pid[:8], s2)]
                checks.append("fixed")
                continue
            dehyph = re.sub(r"(\w)-(\w)", lambda m: m.group(1) + m.group(2).lower(), s2)
            if dehyph != s2 and norm(dehyph) in head:
                names.append(dehyph)
                checks.append("pdf")
            else:
                names.append(s2)
                checks.append("pdf" if norm(s2) in head or norm(s2.split()[-1]) in head else "s2 only")
        out.append({"record_id": f"s2:{pid}", "authors": "; ".join(last_first(n.strip()) for n in names),
                    "check": ",".join(sorted(set(checks)))})
    with (META / "s2_authors_resolved.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["record_id", "authors", "check"])
        w.writeheader()
        w.writerows(out)
    print(f"{len(out)} author lists -> {META / 's2_authors_resolved.csv'}; "
          f"{sum('s2 only' in r['check'] for r in out)} with a name not found on the first page")


if __name__ == "__main__":
    main()
