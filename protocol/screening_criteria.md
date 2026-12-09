# Title/abstract screening criteria (v2)

The same text is used by Claude (step 4) and by the human reviewers (step 5, the blind 20% sample).
At this stage the rule is **when in doubt, keep it**: UNSURE goes on to full-text reading.

Changes from v1 (after the 30-record pilot, 27.11.2026): IC1 now names which language models count; data/ML pipelines
and cloud databases are in scope under runtime conditions; EC7 added for conceptual papers without evaluation;
records get a system-domain tag.

Changes from v0 (after review by Gemini, 27.11.2026): EC5 narrowed so that empirical studies of RCA-agent failures
are kept; triage limited to technical triage on runtime data; explicit rules added for anomaly detection with
localization, pure remediation, and single-node database tuning.

## Scope in one sentence

Studies that use large language models (LLMs) or LLM-based agents to **diagnose failures** (find the root cause,
localize the faulty component, identify the failure type, triage an incident technically, or diagnose *and*
mitigate it) in **cloud, microservice, or other distributed/online software systems** from **runtime data**
(logs, metrics, traces, alerts, production incident reports). Benchmarks, datasets and empirical studies
that evaluate LLMs or LLM agents on these tasks are also in scope, including studies of how those agents fail.

## Inclusion criteria (all three must hold)

| Code | Criterion |
|---|---|
| IC1 | A generative LLM or LLM-based agent is a core part of the proposed method, or the object of the benchmark / empirical study. Counts: generative / instruction-tuned decoder-only or encoder-decoder models (GPT, Claude, Llama, Qwen, DeepSeek, Mistral, Phi, FLAN-T5 and similar SLMs) that reason, generate the diagnosis, or act as an agent. Does not count: encoder-only models (BERT, RoBERTa, DistilBERT, LogBERT) used only to embed or classify logs for a GNN/MLP; that is EC1. If an encoder compresses the input and a generative LLM produces the diagnosis, IC1 holds. |
| IC2 | The task is failure diagnosis: root cause analysis, fault/failure localization, failure-type identification, technical incident triage, or end-to-end diagnosis plus mitigation. |
| IC3 | The target is a cloud, microservice, distributed, or online-service software system (including data-centre infrastructure, Kubernetes platforms, large-scale AI/GPU training clusters, running data/ML pipelines and cloud database instances), and the input is runtime operational data. |

## Exclusion criteria (any one excludes; give the first that applies)

| Code | Criterion | Typical example |
|---|---|---|
| EC1 | No LLM component: classical ML, deep learning, GNN, causal-discovery or statistical methods only. | "GNN-based root cause localization for microservices" |
| EC2 | The task is not failure diagnosis. | Binary anomaly detection only (normal/abnormal, no localization or explanation); log parsing only; autoscaling; scheduling; resource management; incident summarization only; ITSM/help-desk ticket routing without system telemetry; intrusion/attack detection; CTI; SQL or single-node database tuning with no distributed incident. |
| EC3 | The system is not a software/cloud system. | Bearings, power grids, vehicles, manufacturing lines, medical devices, telecom radio-access networks (RAN/5G/6G radio layer). |
| EC4 | Development-time debugging, with no runtime operational data. | Fault localization in source code from failing tests, automated program repair, vulnerability patching, code review, test generation. |
| EC5 | Failure analysis of general-purpose LLM agents outside cloud operations. | Failure attribution for web, coding or OS agents; hallucination detection in general. **Not EC5:** empirical studies of why LLM agents fail at cloud/microservice RCA (e.g. trajectory studies on OpenRCA or RCABench) are IN scope. |
| EC6 | Not a research contribution. | Proceedings front matter, keynote, tutorial, call for papers, abstract-only entry. |
| EC7 | Conceptual paper without empirical evaluation: a reference architecture, framework proposal or vision with no prototype evaluation, case study or experiment. | "We propose a reference architecture for self-healing pipelines" with no results. (Not SECONDARY: that code is reserved for surveys/SoK/mapping studies.) |

## Grey-zone rules

| Case | Decision |
|---|---|
| Anomaly detection that also localizes the faulty component or explains the root cause | INCLUDE (if IC1 and IC3 hold) |
| Pure remediation: the root cause is given as input and the LLM only generates a fix (YAML patch, rollback command) | EXCLUDE, EC2 |
| End-to-end diagnosis + mitigation pipelines (e.g. AIOpsLab-style) | INCLUDE |
| Incident triage on production alerts/logs/telemetry (failure type, responsible service or team) | INCLUDE |
| 5G core / CNFs on Kubernetes, when the method addresses generic K8s/microservice diagnosis | INCLUDE; tied to telecom protocols → EC3 |
| LLM combined with causal graphs, GNNs, TCNs, etc. (hybrids) | INCLUDE (IC1 holds if the LLM is a core part) |
| Q&A / RAG assistants for IT operations | INCLUDE only if the questions answered are about diagnosing failures; otherwise EC2 |
| Data/ML pipelines (Airflow DAGs, Spark jobs, lakehouse, ETL) | INCLUDE if the LLM diagnoses runtime failures of a running pipeline (failed DAG/Spark logs, hung jobs, orchestration failures); generating ETL/SQL code or fixing schemas at development time → EC4 |
| Cloud databases (e.g. D-Bot) | INCLUDE if the LLM diagnoses the root cause of runtime anomalies in database instances (CPU spikes, lock contention, I/O bottlenecks); offline knob/index tuning or slow-query optimization → EC2 |
| Configuration drift (IaC) | INCLUDE only if the drift is analysed as the cause of a failure or incident; drift detection/reconciliation alone → EC2 |

## Secondary studies

Surveys, systematic reviews, SoK and mapping studies that are in scope get `decision = EXCLUDE`, `code = SECONDARY`.
They are not part of the primary corpus but are collected for the comparison with existing surveys (Table 1).

## Output per record

```json
{"record_id": "scopus:2-s2.0-...", "decision": "INCLUDE | EXCLUDE | UNSURE",
 "code": "IC | EC1 ... EC7 | SECONDARY", "domain": "MS | CLOUD | GPU | PIPE | DB | -",
 "reason": "one sentence pointing to the words in the abstract"}
```

`domain` (only for INCLUDE/UNSURE, otherwise `-`): MS = microservices; CLOUD = general cloud & online services
(incl. data-centre infrastructure, Kubernetes platforms, incident management in cloud companies); GPU = distributed
AI/GPU training or inference clusters; PIPE = data/ML pipelines; DB = cloud databases.

- INCLUDE: IC1–IC3 clearly hold.
- UNSURE: at least one IC is plausible but not clear from the abstract (goes to full text).
- EXCLUDE: one EC clearly applies; give that EC.
