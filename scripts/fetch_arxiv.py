"""Fetch arXiv records matching the survey's three concept blocks (see protocol/search_strings.md).

Usage: python3 scripts/fetch_arxiv.py
Output: data/raw/arxiv/arxiv_<date>.csv  (one row per paper, latest version metadata)
"""
import csv
import ssl
import datetime as dt
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "raw" / "arxiv"

BLOCK_A = ['"large language model"', '"large language models"', "LLM", "LLMs",
           '"foundation model"', "GPT", '"language model agent"', '"LLM agent"',
           '"multi-agent"', '"generative AI"', "agentic", '"AI agent"', '"AI agents"']
BLOCK_B = ['"root cause"', "RCA", '"fault localization"', '"fault localisation"',
           '"failure diagnosis"', '"fault diagnosis"', '"incident management"',
           '"incident diagnosis"', '"incident triage"', '"anomaly diagnosis"',
           '"failure analysis"', "AIOps"]
BLOCK_C = ["microservice", "microservices", "cloud", '"distributed system"',
           '"distributed systems"', "kubernetes", '"service system"', "AIOps",
           '"site reliability"', "SRE", "SREs", '"online service"', '"online services"', '"IT operations"', '"software system"', '"software systems"']
CATEGORIES = ["cs.SE", "cs.DC", "cs.AI", "cs.CL", "cs.LG"]
FROM_DATE = dt.date(2022, 1, 1)

API = "https://export.arxiv.org/api/query"
try:
    import certifi
    SSL_CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    SSL_CTX = ssl.create_default_context()
PAGE = 200
NS = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


def block(terms):
    # search title and abstract
    return "(" + " OR ".join(f"ti:{t} OR abs:{t}" for t in terms) + ")"


def build_query():
    cats = "(" + " OR ".join(f"cat:{c}" for c in CATEGORIES) + ")"
    return " AND ".join([block(BLOCK_A), block(BLOCK_B), block(BLOCK_C), cats])


def fetch_page(query, start):
    params = urllib.parse.urlencode({
        "search_query": query, "start": start, "max_results": PAGE,
        "sortBy": "submittedDate", "sortOrder": "descending",
    })
    for attempt in range(5):
        try:
            with urllib.request.urlopen(f"{API}?{params}", timeout=60, context=SSL_CTX) as r:
                return ET.fromstring(r.read())
        except Exception as e:  # arXiv API is flaky; back off and retry
            print(f"  retry {attempt + 1} after error: {e}")
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"failed at start={start}")


def parse_entry(e):
    text = lambda tag: (e.findtext(tag, default="", namespaces=NS) or "").strip()
    arxiv_id = text("a:id").rsplit("/abs/", 1)[-1]
    return {
        "arxiv_id": arxiv_id.split("v")[0] if "v" in arxiv_id else arxiv_id,
        "version_id": arxiv_id,
        "title": " ".join(text("a:title").split()),
        "abstract": " ".join(text("a:summary").split()),
        "authors": "; ".join(a.findtext("a:name", namespaces=NS) for a in e.findall("a:author", NS)),
        "published": text("a:published")[:10],
        "updated": text("a:updated")[:10],
        "doi": text("arxiv:doi"),
        "journal_ref": text("arxiv:journal_ref"),
        "comment": " ".join(text("arxiv:comment").split()),
        "primary_category": (e.find("arxiv:primary_category", NS).get("term")
                             if e.find("arxiv:primary_category", NS) is not None else ""),
        "categories": "; ".join(c.get("term") for c in e.findall("a:category", NS)),
        "url": f"https://arxiv.org/abs/{arxiv_id}",
    }


def main():
    query = build_query()
    root = fetch_page(query, 0)
    total = int(root.findtext("{http://a9.com/-/spec/opensearch/1.1/}totalResults"))
    print(f"arXiv reports {total} hits")

    rows, start = [], 0
    while start < total:
        if start:
            time.sleep(3)  # arXiv API etiquette
            root = fetch_page(query, start)
        entries = root.findall("a:entry", NS)
        if not entries:
            print(f"  empty page at {start}, stopping")
            break
        rows += [parse_entry(e) for e in entries]
        start += PAGE
        print(f"  fetched {len(rows)}/{total}")

    in_window = [r for r in rows if r["published"] >= FROM_DATE.isoformat()]
    today = dt.date.today().isoformat()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"arxiv_{today}.csv"
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["arxiv_id"])
        w.writeheader()
        w.writerows(in_window)
    (OUT_DIR / f"arxiv_query_{today}.txt").write_text(query + "\n")
    print(f"hits={total} fetched={len(rows)} in_window(>= {FROM_DATE})={len(in_window)} -> {out}")


if __name__ == "__main__":
    main()
