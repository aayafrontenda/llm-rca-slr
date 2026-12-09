# Risk of bias: how to fill your check sheet

- Aldiyar fills `rob_check_A.csv` (70 rows, 54 papers), Beka fills `rob_check_B.csv` (69 rows, 51 papers).
- One row = one domain (D2–D5) of one paper. Rows of the same paper are next to each other, so open its PDF once.
- Work alone and do not look at the other sheet. 20 rows are in both sheets, so that we can report agreement.
- When you are done, save it as `rob_check_A_filled.csv` / `rob_check_B_filled.csv` (same columns).
- The form with the full definitions is `protocol/risk_of_bias.md`. Read it once before you start (5 minutes).

## Which papers you got

Every judgement the model rated **high** went to one of us (109 in total), plus 20 shared rows (10 high, 10 others).
So almost every row says `high`: the point is to confirm or overturn it. You do not check the other domains.

## Columns

- `pdf_txt`: path to the PDF.
- `domain`: D2 ground truth, D3 comparators, D4 leakage / tuning on test data, D5 variability and selective reporting.
- `model`: the model's proposal (`low`, `some`, `high`, or `na` for D3 only).
- `evidence`: quotes from the paper in "double quotes", then the model's reasoning in [square brackets].
  The quotes were checked automatically and all appear in the paper; the reasoning was not checked.
- `quote_found`: `yes` if the quote is in the PDF **and** supports the judgement, `no` if not.
- `final`: **your decision**: `low`, `some`, `high`, or `na` (D3 only). Copy `model` if you agree.
- `comment`: optional, one short line, e.g. why you changed it.

## Quick reminders from the form

| Domain | low | some | high |
|---|---|---|---|
| D2 | labelled root cause + objective metric, or blinded experts | LLM judge or human rating with rubric and >1 rater; BLEU/ROUGE as main outcome | only the authors' own judgement, or an LLM judge with no rubric/agreement |
| D3 | baselines rerun on same data/faults/LLM | numbers copied from other papers, different LLM, ablations only | no comparison at all |
| D4 | explicit split, or test data newer than the LLM cutoff | not reported | test incidents used for prompts, few-shot, retrieval memory or fine-tuning |
| D5 | repeated runs with variance, or deterministic decoding; everything announced is reported | single run, no variance | announced datasets/metrics missing, or only selected cases |

"Not reported" = `some`, unless the table says otherwise.

## One more thing for Beka (from the extraction rounds)

In `data/processed/dual_extraction/human/round2_author_decisions.csv`, the QwenRCA paper
(`scopus:2-s2.0-105041760101`, field `eval_setting`) was decided by Aldiyar as `prod-replay`: the 74% MTTR reduction
comes from the offline test split, not from live use. Please check the reason in that row and write `B` in the
`confirmed_by` column if you agree (both duplicate rows), or tell Aldiyar if you don't.
