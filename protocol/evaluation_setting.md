# Evaluation setting (recode of the `production` field, round 2)

Added after the draft review (8 Dec 2026). The binary `production` field (yes/no, "evaluated on real production
data or deployed") mixed two different things: live use in production, and an offline experiment on data that was
once collected in production. This field separates real production observations from controlled tests and
demonstrations.

## Categories

Record **every** setting the paper reports an evaluation in (`settings`, a list), and the strongest one
(`primary`) using the order deployed > prod-replay > testbed > benchmark > demo.

| Code | Meaning | Typical evidence |
|---|---|---|
| `deployed` | The system was put into use in a real production environment and the paper reports outcomes **from that use**: live incidents handled, a deployment period, on-call engineer feedback, adoption numbers. | "deployed in X for 6 months", "used by N on-call engineers", "handled M live incidents" |
| `prod-replay` | Offline, controlled experiment on incidents, tickets or telemetry **collected from a real production system** of a named or described organisation (usually private, in-house data). The system was not running live. | "dataset of 653 incidents from Microsoft", "historical tickets of company X" |
| `testbed` | Faults injected or scenarios run in an environment the authors operate: microservice demo systems (Train-Ticket, Online Boutique, Sock Shop, Hipster Shop, TeaStore, SocialNetwork/DeathStarBench), a Kubernetes cluster, a simulator, or a live benchmark environment run by the authors (e.g. AIOpsLab, ITBench, SREGym scenarios executed by the authors). | "we inject CPU/network faults into Train-Ticket" |
| `benchmark` | Only pre-recorded public datasets or benchmarks, used as released (OpenRCA, RCAEval, AIOps Challenge datasets, LogHub, Nezha/Eadro datasets, ...). Public datasets count here **even if they were originally collected in production**. | "we evaluate on OpenRCA and RCAEval" |
| `demo` | No quantitative evaluation: an illustrative case study, a walk-through, a demo, or qualitative feedback only. Also use when the paper has no evaluation at all. | "we illustrate on an example incident" |

## Rules

- Claims are not evidence: "can be deployed", "designed for production", "production-ready" do not make a
  study `deployed`. Require reported outcomes of actual use.
- A company-internal dataset that the paper only names ("industrial dataset from company X") is `prod-replay`.
  If the paper releases it publicly, it is still `prod-replay` for that paper.
- Synthetic or LLM-generated incidents are `testbed` when produced by running a system, otherwise `benchmark`
  if taken from a released dataset, or `demo` if a handful of hand-written examples.
- `evidence`: one short verbatim quote or a section/table pointer for the strongest setting.
