# Cite, but not part of the review corpus

Works excluded at full text (they are not in PRISMA "included", the taxonomy tables or the counts) that are still
useful context, e.g. in Section 3 (Background) or Section 8 (Challenges). Cite them with `\cite{key}`; do not count
them as reviewed studies and do not put them in the per-study tables.

| Bib key | Work | Excluded as | Useful for |
|---|---|---|---|
| `yu2026freezing` | Freezing the Crime Scene: state-snapshot paradigm for reproducible agentic SRE evaluation (FSE Companion, 5-page vision) | EC7, no empirical evaluation | Reproducibility of agent evaluation (Sec. 6/8); companion to Cloud-OpsBench (`wang2026cloud`, included) |
| `singh2026agentic` | Agentic Correlation Engine: LLM-built knowledge graphs for firewall alert correlation | EC3, network appliances, not a cloud system | Same KG + LLM idea in an adjacent domain (Sec. 3) |
| `sun2025d`, `zhou2023llm` | D-Bot SIGMOD demo; LLM As DBA (arXiv vision paper) | DUP of the full D-Bot paper (PVLDB 2024, via snowballing; bib key added when snowball studies are merged) | Cite with the full D-Bot paper when describing D-Bot |
