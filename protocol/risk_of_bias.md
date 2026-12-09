# Risk of bias: assessment form (draft)

Quality scores (QAC1–QAC6) measure **reporting quality**: can a reader understand the study and repeat it?
Risk of bias asks a different question: **could the reported result be systematically better than the method's real
performance?** A study can score 6/6 on QAC and still be at high risk of bias, for example when it is judged by an
LLM on faults its authors chose.

Each domain is judged **Low**, **Some concerns** or **High**, with a quote from the paper as evidence.
"Not reported" counts as **Some concerns** unless the domain says otherwise.

## D1. Evaluation data and faults
Are the failures realistic and chosen independently of the method?
- **Low**: deployed or production replay, or a public benchmark/dataset that the authors did not build for this paper.
- **Some concerns**: only the authors' own fault injection on a testbed, or a benchmark built by the same authors.
- **High**: demonstration or hand-picked case studies only.

Derived from the adjudicated evaluation setting and dataset fields; no new reading needed except "benchmark built by
the same authors".

## D2. Ground truth and outcome measurement
Is correctness measured against known root causes, independently of the method?
- **Low**: labelled ground truth (injected fault, root cause recorded in the incident) with an objective metric
  (top-k accuracy, exact match, F1), or blinded expert raters.
- **Some concerns**: LLM-as-judge or human rating with a stated rubric and more than one rater; text-similarity
  metrics (BLEU, ROUGE, BERTScore) as the main outcome.
- **High**: only the authors' own judgement, or only an LLM judge with no rubric or agreement check.

## D3. Comparators
Is the comparison with other methods fair?
- **Low**: baselines run by the authors on the same data, the same faults and, where they use one, the same LLM.
- **Some concerns**: baseline numbers copied from other papers, a different LLM for the baselines, or ablations only.
- **High**: no comparison at all.
- **Not applicable**: empirical studies that do not compare methods.

## D4. Data leakage and tuning on the test set
Were the test incidents kept separate from anything used to build the method?
- **Low**: an explicit split between the incidents used for prompts, few-shot examples, retrieval memory or fine-tuning
  and the test incidents, or test data released after the LLM's training cutoff.
- **Some concerns**: not reported.
- **High**: the test incidents were used for prompt design, few-shot examples or fine-tuning, or the retrieval memory
  contains the test incidents.

## D5. Variability and selective reporting
Do the results hold beyond one lucky run?
- **Low**: repeated runs with the variance reported, or deterministic decoding stated; all datasets and metrics named
  in the method section are reported.
- **Some concerns**: a single run with no variance reported.
- **High**: results reported only for selected cases, or datasets or metrics announced in the method section are
  missing from the results.

## Overall judgement
- **Low**: all applicable domains Low.
- **High**: at least one domain High.
- **Some concerns**: otherwise.

## Procedure
1. A model proposes a judgement for D2–D5 with a quote from the full text, the same way as for the evaluation setting.
   D1 comes from the adjudicated fields.
2. The check is per judgement (one domain of one study). Every judgement the model rated High (109 in 75 studies) is
   checked by one author, split by study so that each author opens a PDF once. 20 judgements (10 rated High, 10 others,
   at random) are checked by both, so that agreement (Cohen's κ, Gwet's AC1) can be reported. About 70 rows per author.
   (Changed on 9 Dec 2026, first from "a random 20% each plus every High", about 95 studies × 4 domains per author, then
   from 57 studies × 4 domains per author, both too large for two authors.)
3. The authors decide disagreements together.
4. The result is shown as a summary table: domains × judgement, and overall judgement by evaluation setting and paradigm.
   The main claims of the synthesis are checked again on the studies with an overall judgement of Low or Some concerns.
