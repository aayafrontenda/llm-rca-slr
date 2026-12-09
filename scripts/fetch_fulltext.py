"""Funnel step 6a: retrieve full texts of the records kept at title/abstract screening (open-access only).

Usage: <venv>/bin/python -I scripts/fetch_fulltext.py [snowball]   (needs pypdf + certifi; see README)
       "snowball" = records kept from citation searching, logged to data/processed/snowball/fulltext_retrieval_snowball.csv
Order of sources per record: arXiv id -> OpenAlex (by DOI: best open-access PDF, or an arXiv location) ->
arXiv title search. Paywalled papers are listed for manual download through the university library.
Writes: data/fulltext/pdf/<id>.pdf, data/fulltext/txt/<id>.txt, data/processed/fulltext_retrieval.csv
Re-running skips records whose text already exists, and picks up PDFs dropped manually into
data/fulltext/manual/<safe_id>.pdf.
"""
import csv
import json
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from difflib import SequenceMatcher
from pathlib import Path

import certifi
from pypdf import PdfReader

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "data" / "processed"
FT = ROOT / "data" / "fulltext"
PDF, TXT, MANUAL = FT / "pdf", FT / "txt", FT / "manual"
CTX = ssl.create_default_context(cafile=certifi.where())
UA = {"User-Agent": "slr-fulltext-fetcher/1.0 (academic systematic review)"}
NS = {"a": "http://www.w3.org/2005/Atom"}


def safe(rid):
    return re.sub(r"[^A-Za-z0-9._-]", "_", rid)


def get(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return r.read(), r.headers.get("Content-Type", "")


def norm(t):
    return re.sub(r"[^a-z0-9]", "", t.lower())


def openalex(doi):
    try:
        data, _ = get("https://api.openalex.org/works/doi:" + urllib.parse.quote(doi.strip()))
        w = json.loads(data)
    except Exception:
        return []
    urls = []
    best = (w.get("best_oa_location") or {})
    if best.get("pdf_url"):
        urls.append(best["pdf_url"])
    for loc in w.get("locations") or []:
        lp = loc.get("landing_page_url") or ""
        m = re.search(r"arxiv\.org/abs/(\d{4}\.\d{4,5})", lp)
        if m:
            urls.append(f"https://arxiv.org/pdf/{m.group(1)}")
        elif loc.get("pdf_url") and loc["pdf_url"] not in urls:
            urls.append(loc["pdf_url"])
    return urls


def semantic_scholar(doi):
    url = ("https://api.semanticscholar.org/graph/v1/paper/DOI:" + urllib.parse.quote(doi.strip())
           + "?fields=externalIds,openAccessPdf")
    for attempt in range(3):
        try:
            data, _ = get(url)
            w = json.loads(data)
            break
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(5 * (attempt + 1))
                continue
            return []
        except Exception:
            return []
    else:
        return []
    urls = []
    aid = (w.get("externalIds") or {}).get("ArXiv")
    if aid:
        urls.append(f"https://arxiv.org/pdf/{aid}")
    pdf = (w.get("openAccessPdf") or {}).get("url")
    if pdf:
        urls.append(pdf)
    time.sleep(1.1)
    return urls


def arxiv_by_title(title):
    q = urllib.parse.quote(f'ti:"{title[:180]}"')
    try:
        data, _ = get(f"https://export.arxiv.org/api/query?search_query={q}&max_results=3")
        time.sleep(3)
    except Exception:
        return None
    for e in ET.fromstring(data).findall("a:entry", NS):
        t = " ".join((e.findtext("a:title", "", NS) or "").split())
        if SequenceMatcher(None, norm(t), norm(title)).ratio() >= 0.93:
            return e.findtext("a:id", "", NS).rsplit("/abs/", 1)[-1].split("v")[0]
    return None


def pdf_to_text(path):
    reader = PdfReader(str(path))
    out = []
    for p in reader.pages:  # a page that fails (e.g. an oversized image stream) is skipped, not the whole paper
        try:
            out.append(p.extract_text() or "")
        except Exception:
            out.append("")
    return "\n".join(out)


def main():
    for d in (PDF, TXT, MANUAL):
        d.mkdir(parents=True, exist_ok=True)
    snow = len(sys.argv) > 1 and sys.argv[1] == "snowball"  # records from citation searching (scripts/snowball.py)
    src_csv = PROC / "snowball" / "screen_snowball.csv" if snow else PROC / "screen_llm.csv"
    kept = [r for r in csv.DictReader(src_csv.open()) if r["decision"] in ("INCLUDE", "UNSURE")]
    log_path = PROC / "snowball" / "fulltext_retrieval_snowball.csv" if snow else PROC / "fulltext_retrieval.csv"
    log = {r["record_id"]: r for r in csv.DictReader(log_path.open())} if log_path.exists() else {}
    for i, r in enumerate(kept, 1):
        rid, sid = r["record_id"], safe(r["record_id"])
        txt = TXT / f"{sid}.txt"
        if txt.exists() and txt.stat().st_size > 2000:
            continue
        manual = MANUAL / f"{sid}.pdf"
        tried, got, src = [], None, ""
        if manual.exists():
            got, src = manual, "manual"
        else:
            cands = []
            if r["arxiv_id"]:
                cands.append(("arxiv", f"https://arxiv.org/pdf/{r['arxiv_id']}"))
            if r["doi"]:
                cands += [("openalex", u) for u in openalex(r["doi"])]
                cands += [("s2", u) for u in semantic_scholar(r["doi"]) if u not in {c[1] for c in cands}]
            def lazy_title():  # arXiv title search only if nothing else worked
                aid = arxiv_by_title(r["title"])
                return [("arxiv-title", f"https://arxiv.org/pdf/{aid}")] if aid else []
            for name, url in cands + [("__title__", "")]:
                if name == "__title__":
                    if got:
                        break
                    extra = lazy_title()
                    if not extra:
                        break
                    name, url = extra[0]
                tried.append(url)
                try:
                    data, ctype = get(url)
                    if data[:5] != b"%PDF-":
                        continue
                    out = PDF / f"{sid}.pdf"
                    out.write_bytes(data)
                    got, src = out, f"{name}:{url}"
                    break
                except Exception:
                    continue
                finally:
                    time.sleep(1)
        status, nchar = "not_retrieved", 0
        if got:
            try:
                text = pdf_to_text(got)
                nchar = len(text)
                if nchar > 2000:
                    txt.write_text(text, encoding="utf-8", errors="replace")
                    status = "ok"
                else:
                    status = "pdf_no_text"
            except Exception as e:
                status = f"pdf_error:{type(e).__name__}"
        log[rid] = {"record_id": rid, "decision": r["decision"], "title": r["title"], "doi": r["doi"],
                    "status": status, "source": src, "chars": nchar, "tried": " | ".join(tried)}
        print(f"[{i}/{len(kept)}] {status:14s} {rid[:45]:45s} {src[:60]}", flush=True)
    rows = list(log.values())
    with log_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["record_id", "decision", "title", "doi", "status", "source", "chars", "tried"])
        w.writeheader()
        w.writerows(rows)
    ok = sum(r["status"] == "ok" for r in rows)
    print(f"done: {ok}/{len(kept)} with text; missing list in {log_path}")


if __name__ == "__main__":
    sys.exit(main())
