# Search protocol

Search date: record the exact date of each export in the log table below. The paper reports these numbers.
Window: 2022-01-01 to 2026-11-30. Language: English.

Scope (target 100–200 included): LLM / LLM-agent based **failure diagnosis** in cloud and distributed systems.
Core: root cause analysis (RCA) in microservices. Also in scope: fault localization, incident triage and diagnosis,
log/trace-based diagnosis, and RCA/AIOps benchmarks for LLMs.

The query is deliberately broad: precision comes from screening, not from the query.

## Query validation (recall on known seed papers)

v1 missed OpsHarness (arXiv 2608.25661): its abstract says "agents" and "SREs", not "LLM agent"/"cloud".
v2 adds agentic / "AI agent" to block A and SRE / "online service" / "IT operations" / "software system" to block C.
arXiv: v1 106 hits → v2 320 hits; all 13 LLM-based seed papers found. RCAEval (2412.17015) is not matched
by design (no LLM in its abstract); it enters through snowballing.

## Concept blocks

| Block | Terms |
|---|---|
| A: LLM | "large language model*", LLM*, "foundation model*", GPT*, "language model agent*", "LLM agent*", "multi-agent", "generative AI", agentic, "AI agent*" |
| B: Diagnosis task | "root cause*", RCA, "fault locali?ation", "failure diagnosis", "fault diagnosis", "incident management", "incident diagnosis", "incident triage", "anomaly diagnosis", "failure analysis", AIOps |
| C: System | microservice*, cloud, "distributed system*", kubernetes, "service system*", AIOps, "site reliability", SRE*, "online service*", "IT operations", "software system*" |

Query = A AND B AND C, over title, abstract and keywords.

## Scopus (Advanced search)

Scopus rejects wildcards inside quoted phrases, so phrases have no `*`. Scopus already matches plural forms of quoted phrases.
```
TITLE-ABS-KEY ( ( "large language model" OR llm* OR "foundation model" OR gpt* OR "language model agent" OR "LLM agent" OR "multi-agent" OR "generative AI" OR agentic OR "AI agent" ) AND ( "root cause" OR rca OR "fault localization" OR "fault localisation" OR "failure diagnosis" OR "fault diagnosis" OR "incident management" OR "incident diagnosis" OR "incident triage" OR "anomaly diagnosis" OR "failure analysis" OR aiops ) AND ( microservice* OR cloud OR "distributed system" OR kubernetes OR "service system" OR aiops OR "site reliability" OR sre OR sres OR "online service" OR "IT operations" OR "software system" ) ) AND PUBYEAR > 2021 AND PUBYEAR < 2027 AND ( LIMIT-TO ( LANGUAGE , "English" ) )
```

Export: CSV with **Citation information + Bibliographical information + Abstract & keywords**.
One export holds up to 20,000 records. If the export is refused, split by `PUBYEAR = 2022` … `PUBYEAR = 2026` and save one file per year.

## Web of Science (Core Collection, Advanced search)

```
TS=( ("large language model*" OR LLM* OR "foundation model*" OR GPT* OR "language model agent*" OR "LLM agent*" OR "multi-agent" OR "generative AI" OR agentic OR "AI agent*") AND ("root cause*" OR RCA OR "fault locali?ation" OR "failure diagnosis" OR "fault diagnosis" OR "incident management" OR "incident diagnosis" OR "incident triage" OR "anomaly diagnosis" OR "failure analysis" OR AIOps) AND (microservice* OR cloud OR "distributed system*" OR kubernetes OR "service system*" OR AIOps OR "site reliability" OR SRE OR SREs OR "online service*" OR "IT operations" OR "software system*") ) AND PY=(2022-2026)
```
Language: English (left-hand filter). Export: **Tab delimited file**, record content **Full Record**, records 1–1000, then 1001–2000 and so on (WoS caps a file at 1,000).
Save as `data/raw/wos/wos_<from>-<to>.txt`.

## IEEE Xplore (Advanced search → Command search)

IEEE caps a query at about 25 terms, so this version keeps the core terms of each block (23 terms).
```
("All Metadata":"large language model" OR "All Metadata":LLM* OR "All Metadata":"foundation model" OR "All Metadata":GPT* OR "All Metadata":"multi-agent" OR "All Metadata":agentic OR "All Metadata":"AI agent") AND ("All Metadata":"root cause" OR "All Metadata":RCA OR "All Metadata":"fault localization" OR "All Metadata":"failure diagnosis" OR "All Metadata":"fault diagnosis" OR "All Metadata":"incident management" OR "All Metadata":"incident diagnosis" OR "All Metadata":AIOps) AND ("All Metadata":microservice* OR "All Metadata":cloud OR "All Metadata":"distributed system" OR "All Metadata":kubernetes OR "All Metadata":SRE OR "All Metadata":"online service" OR "All Metadata":"IT operations" OR "All Metadata":"software system")
```
Year filter 2022–2026 (left-hand slider). Export: **Export → Search Results → CSV**. If it caps the export, split by year.
Save as `data/raw/ieee/ieee_<date>.csv`.

## ACM Digital Library (Advanced search)

Collection **The ACM Full-Text collection** (ACM's own publications; other publishers are covered by Scopus/IEEE).
The query actually run is in `protocol/acm_query.txt` (pasted into Edit Query). Each term is searched in Title OR Abstract
OR Keywords, and the three blocks are joined with AND, which mirrors Scopus TITLE-ABS-KEY. A full-text ("Anywhere") search
returned ~2,700 records, mostly papers that only cite LLM work, and was rejected for consistency with the other databases.
Concept blocks (same as below):
```
("large language model" OR LLM OR LLMs OR "foundation model" OR GPT OR "multi-agent" OR agentic OR "AI agent") AND ("root cause" OR RCA OR "fault localization" OR "failure diagnosis" OR "fault diagnosis" OR "incident management" OR "incident diagnosis" OR AIOps) AND (microservice OR microservices OR cloud OR "distributed system" OR kubernetes OR SRE OR "online service" OR "IT operations" OR "software system")
```
Export: tick **Select all** → **Export Citations** → BibTeX → Download. If only one page is selected at a time,
set 50 results per page and export page by page. Save as `data/raw/acm/acm_<n>.bib`.

## arXiv (cs.SE, cs.DC, cs.AI, cs.CL, cs.LG)

Pulled by script through the arXiv API (`scripts/fetch_arxiv.py`), with the same blocks over title + abstract.

## Google Scholar

Not used for the main search (no bulk export, results are not reproducible). Used only for backward/forward
snowballing (the "Cited by" lists of OpenRCA, RCAEval, RCACopilot, mABC). Snowballing results go into the PRISMA box "records from other sources".

## Export log (fill in; these are PRISMA numbers)

| Database | Date | Hits shown | Records exported | File(s) | Notes |
|---|---|---|---|---|---|
| Scopus | | | | | |
| WoS | | | | | |
| IEEE Xplore | | | | | |
| ACM DL | | | | | |
| arXiv | | | | | |
