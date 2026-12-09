# Survey: LLM-Based Root Cause Analysis in Cloud Microservices

Target: Expert Systems with Applications (Elsevier). Template: `elsarticle`, review mode, author-year (`elsarticle-harv`).
Included studies: 100–200. Paper: 50+ pages.

## Folders

```
protocol/        search strings, inclusion/exclusion criteria, screening prompt
data/raw/<db>/   untouched exports from each database (never edit these)
data/processed/  merged, deduplicated and screened tables
scripts/         merge, dedup, screening, sampling, agreement, PRISMA counts
paper/           LaTeX sources (synced to Overleaf)
```

## Funnel (every step writes its counts to data/processed/prisma_counts.json)

| # | Step | Who | Output |
|---|---|---|---|
| 1 | Search + export each database | humans | `data/raw/<db>/*` and the export log in `protocol/search_strings.md` |
| 2 | Merge + deduplicate (DOI, then normalized title) | script | `records_merged.csv`, `records_dedup.csv` |
| 3 | Automatic filters (year, language, document type, < 4 pages) | script | `records_filtered.csv` |
| 4 | Title/abstract screening against EC/IC codes | Claude (API, cost approved first) | `screen_llm.csv` (decision, criterion code, one-line reason) |
| 5 | Human check of a random 20% sample, stratified include/exclude, done blind | Aldiyar + Beka independently | `screen_human.csv` → agreement %, Cohen's κ, confusion matrix, list of disagreements and how each was resolved |
| 6 | Full-text eligibility + quality scoring (QAC1–6) | humans (+ Claude for extraction help) | `fulltext.csv` with an exclusion reason for every drop |
| 7 | Snowballing (Cited by of seed papers) | humans | added as "other sources" |
| 8 | Data extraction form → Tables 3 and 4 | humans + Claude | `extraction.csv` |

Rule: every record keeps one row in a single log, and every drop has a reason code. The PRISMA numbers are computed from that log, so they always add up.
# survey-paper
