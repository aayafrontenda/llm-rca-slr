"""Funnel step 6b: condense each retrieved full text into a digest for eligibility + extraction, and batch them.

Usage: python3 scripts/make_digests.py [batch_size]
Keeps the parts needed for the extraction form: the opening (abstract + introduction), the method overview, the
evaluation/experiment setup and results, and limitations/conclusion. Caps each digest at ~16k characters.
Writes data/fulltext/digests/ft_batch_XX.txt
"""
import csv
import json
import re
import sys
from pathlib import Path

csv.field_size_limit(10**9)
ROOT = Path(__file__).resolve().parent.parent
FT = ROOT / "data" / "fulltext"
PROC = ROOT / "data" / "processed"

HEAD = re.compile(r"^\s*(?:\d+(?:\.\d+)*\.?|[IVX]+\.)?\s*([A-Z][A-Za-z &\-]{2,60})\s*$")
WANT = {"method": ("approach", "method", "framework", "design", "overview", "system", "architecture"),
        "eval": ("evaluation", "experiment", "results", "dataset", "benchmark", "setup", "implementation"),
        "end": ("limitation", "threat", "discussion", "conclusion", "lessons")}


def sections(text):
    out, cur, buf = [], "_start", []
    for line in text.splitlines():
        m = HEAD.match(line)
        if m and len(line.split()) <= 7:
            out.append((cur, "\n".join(buf)))
            cur, buf = m.group(1).lower(), []
        else:
            buf.append(line)
    out.append((cur, "\n".join(buf)))
    return out


def digest(text):
    text = re.split(r"\n\s*(?:References|REFERENCES|Bibliography)\s*\n", text)[0]
    text = re.sub(r"[ \t]+", " ", text)
    secs = sections(text)
    parts = [("OPENING", text[:6000])]
    for kind, cap in (("method", 3000), ("eval", 5000), ("end", 2000)):
        chunk = "\n".join(body for name, body in secs if any(k in name for k in WANT[kind]))
        if chunk.strip():
            parts.append((kind.upper(), chunk[:cap]))
    if len(parts) == 1:  # no headings detected: take evenly spaced slices
        n = len(text)
        parts += [("MIDDLE", text[n // 3: n // 3 + 5000]), ("LATE", text[2 * n // 3: 2 * n // 3 + 5000])]
    return "\n\n".join(f"[{k}]\n{v.strip()}" for k, v in parts)[:16000]


def main():
    size = int(sys.argv[1]) if len(sys.argv) > 1 else 25
    log = [r for r in csv.DictReader((PROC / "fulltext_retrieval.csv").open()) if r["status"] == "ok"]
    screen = {r["record_id"]: r for r in csv.DictReader((PROC / "screen_llm.csv").open())}
    out = FT / "digests"
    out.mkdir(parents=True, exist_ok=True)
    # incremental: skip records already extracted, keep old batches, continue numbering after them
    done = {json.loads(l)["record_id"] for p in (PROC / "extraction").glob("*.jsonl")
            for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}
    log = [r for r in log if r["record_id"] not in done]
    first = len(list(out.glob("ft_batch_*.txt")))
    for b in range(0, len(log), size):
        with (out / f"ft_batch_{first + b // size + 1:02d}.txt").open("w", encoding="utf-8") as f:
            for r in log[b:b + size]:
                sid = re.sub(r"[^A-Za-z0-9._-]", "_", r["record_id"])
                text = (FT / "txt" / f"{sid}.txt").read_text(encoding="utf-8", errors="ignore")
                s = screen[r["record_id"]]
                f.write(f"#### {r['record_id']}\nTITLE: {s['title']}\nVENUE/YEAR: {s['venue']} ({s['year']})\n"
                        f"SCREENING: {s['decision']} {s['code']} {s['domain']} -- {s['reason']}\n{digest(text)}\n\n")
    print(f"{len(log)} new digests in {-(-len(log) // size)} batches (from {first + 1:02d}) -> {out}")


if __name__ == "__main__":
    main()
