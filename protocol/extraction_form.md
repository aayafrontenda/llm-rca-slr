# Full-text eligibility and data extraction form (v1)

Applied to every report retrieved after title/abstract screening. Eligibility uses the same criteria as screening
(`protocol/screening_criteria.md`, v2), now judged on the full text: **there is no UNSURE at this stage**.
Taxonomy follows the two dimensions agreed for Section 4 (paradigm × task) plus cross-cutting attributes.

## Output: one JSON object per study

| Field | Values | Notes |
|---|---|---|
| `record_id` | as given | |
| `ft_decision` | `INCLUDE` / `EXCLUDE` | |
| `ft_code` | `IC` / `EC1`–`EC7` / `SECONDARY` / `DUP` | `DUP` = another version of a study already in the set (give the other id in `notes`) |
| `domain` | `MS` / `CLOUD` / `GPU` / `PIPE` / `DB` | microservices; general cloud & online services; AI/GPU clusters; data/ML pipelines; cloud databases |
| `task` | `TRIAGE` / `RCL` / `E2E` / `BENCH` / `EMPIRICAL` | incident triage & fault classification; root cause localization; end-to-end diagnosis + mitigation; benchmark/dataset paper; empirical study of LLMs/agents |
| `paradigm` | `NONAGENT` / `WORKFLOW` / `AGENT` / `HYBRID` / `NA` | prompting/RAG/fine-tuning single pass; SOP/fixed workflow; autonomous tool-using agent(s); LLM + graph/causal/GNN/statistical model; NA for benchmarks/empirical studies without a new method |
| `multi_agent` | `yes` / `no` | |
| `modalities` | subset of `L,M,T,K,A,C` | logs, metrics, traces, tickets/incident reports, alerts, code/config |
| `knowledge` | subset of `SOP,GRAPH,CAUSAL,RAG,MEMORY,FT,TOOLS` or `none` | external knowledge / adaptation used |
| `llms` | free text | e.g. "GPT-4o, Qwen2.5-7B (fine-tuned)" |
| `datasets` | free text | benchmarks and datasets, e.g. "OpenRCA; RCAEval RE2; private (Microsoft incidents)" |
| `production` | `yes` / `no` | evaluated on real production data or deployed |
| `metrics` | free text | e.g. "AC@1, AC@3, MRR, cost per case" |
| `headline_result` | free text, ≤ 25 words | best reported result **with metric and dataset**, numbers copied exactly from the paper |
| `artefacts` | `yes` / `no` | code or data released |
| `qac` | six values from {0, 0.5, 1} | QAC1 architecture clear; QAC2 modalities stated; QAC3 public benchmark or described production dataset; QAC4 strong baselines; QAC5 limitations (cost/latency/errors) discussed; QAC6 artefacts available |
| `notes` | free text, ≤ 30 words | anything a writer needs: key insight, failure analysis, caveats |

Rules: copy numbers exactly; never infer a number that is not in the text; if the text is only partly available, say so in `notes`.
