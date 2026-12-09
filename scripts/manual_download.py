"""Help with paywalled full texts.

  python3 scripts/manual_download.py list      -> data/fulltext/TO_DOWNLOAD.md (clickable DOI links, INCLUDE first,
                                                  split alternately so both get INCLUDE first)
  <venv>/bin/python -I scripts/manual_download.py match
                                               -> reads any-named PDFs from data/fulltext/inbox/, finds which record
                                                  each one is by the title on its first pages, and copies it to
                                                  data/fulltext/manual/<id>.pdf (then re-run fetch_fulltext.py)
"""
import csv
import re
import shutil
import sys
from difflib import SequenceMatcher
from pathlib import Path

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
PROC, FT = ROOT / "data" / "processed", ROOT / "data" / "fulltext"


def safe(rid):
    return re.sub(r"[^A-Za-z0-9._-]", "_", rid)


def norm(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())


def missing():
    log = list(csv.DictReader((PROC / "fulltext_retrieval.csv").open()))
    screen = {r["record_id"]: r for r in csv.DictReader((PROC / "screen_llm.csv").open())}
    rows = [dict(r, venue=screen[r["record_id"]]["venue"], year=screen[r["record_id"]]["year"])
            for r in log if r["status"] != "ok" and not (FT / "manual" / f"{safe(r['record_id'])}.pdf").exists()]
    return sorted(rows, key=lambda r: (r["decision"] != "INCLUDE", r["venue"]))


def make_list():
    rows = missing()
    out = ["# Full texts to download through the NU library", "",
           "Click the link, download the PDF, save it into the shared folder `inbox/` with **any file name**.",
           "INCLUDE papers come first: do those before UNSURE. Tick the box when done.", ""]
    for who, part in (("Aldiyar", rows[0::2]), ("Bekarys", rows[1::2])):
        out += [f"## {who} ({len(part)} papers)", ""]
        for r in part:
            link = f"https://doi.org/{r['doi']}" if r["doi"] else \
                   f"https://scholar.google.com/scholar?q={re.sub(r'[^A-Za-z0-9]+', '+', r['title'])}"
            out.append(f"- [ ] **{r['decision']}** [{r['title']}]({link}) — {r['venue']} ({r['year']})")
        out.append("")
    (FT / "inbox").mkdir(parents=True, exist_ok=True)
    (FT / "TO_DOWNLOAD.md").write_text("\n".join(out), encoding="utf-8")
    inc = sum(r["decision"] == "INCLUDE" for r in rows)
    print(f"{len(rows)} to download ({inc} INCLUDE, {len(rows) - inc} UNSURE) -> {FT / 'TO_DOWNLOAD.md'}")


def match():
    from pypdf import PdfReader
    rows = missing()
    (FT / "manual").mkdir(parents=True, exist_ok=True)
    matched, unmatched = 0, []
    for pdf in sorted((FT / "inbox").rglob("*.pdf")):
        try:
            reader = PdfReader(str(pdf))
            head = norm(" ".join((p.extract_text() or "") for p in reader.pages[:2]))[:6000]
        except Exception as e:
            unmatched.append(f"{pdf.name} (unreadable: {type(e).__name__})")
            continue
        best, score = None, 0.0
        for r in rows:
            t = norm(r["title"])
            if t and t in head:
                best, score = r, 1.0
                break
            s = SequenceMatcher(None, t, head[:len(t) * 3]).find_longest_match(0, len(t), 0, min(len(head), len(t) * 3)).size / max(1, len(t))
            if s > score:
                best, score = r, s
        if best and score >= 0.85:
            shutil.copy2(pdf, FT / "manual" / f"{safe(best['record_id'])}.pdf")
            rows.remove(best)
            matched += 1
        else:
            unmatched.append(f"{pdf.name} (best {score:.2f}: {best['title'][:60] if best else '-'})")
    print(f"matched {matched}; unmatched {len(unmatched)}")
    for u in unmatched:
        print("  ?", u)


if __name__ == "__main__":
    {"list": make_list, "match": match}[sys.argv[1] if len(sys.argv) > 1 else "list"]()
