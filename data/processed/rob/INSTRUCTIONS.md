# Risk-of-bias pass: instructions for the model reader

You judge risk of bias for the studies in one batch file (`rob_batch_NN.json`). The form is
`protocol/risk_of_bias.md`: read it first, and use its definitions exactly.

For each study in the batch:
1. Read the text at `txt` (full text without the reference list). Read all of it; do not judge from the abstract.
   If D4 or D5 is still unclear, check the appendix after the references in the full text at
   `data/fulltext/txt/<same file name>`.
2. Judge **D2, D3, D4, D5** as `low`, `some`, `high` (D3 may also be `na`, only for studies that compare no methods,
   e.g. purely empirical studies).
3. For each judgement give `evidence` in this exact form: `Sec 4.2: "<verbatim quote>" [your short reason]`.
   - The quote must be copied **character for character** from the text file (at most ~40 words; you may join two
     quotes with ` ... `). Never paraphrase inside the double quotes: a second human reader searches for it in the PDF.
   - Your own words go only in the square brackets.
   - When the judgement rests on something the paper does not report, write `not reported: <what you looked for>`.

4. Also answer `own_benchmark`: `yes` if the main evaluation data is a benchmark or dataset built by the same authors in
   this or an earlier paper of theirs, otherwise `no` (needed for D1), with evidence.

Rules:
- Judge what the paper reports, not what is plausible. Missing information is `some`, never `low`.
- D2 for studies with several outcome types: judge the **headline** outcome (the one in the abstract).
- D3: an ablation of the authors' own method is not a comparator.
- D4: few-shot examples, retrieval memory/knowledge base, fine-tuning data and prompt tuning all count. A public
  benchmark released before the LLM's training cutoff, with no discussion of contamination, is `some`.
- D5: LLM outputs vary between runs. `low` needs repeated runs with variance or a stated deterministic setting
  (e.g. temperature 0) **and** no announced dataset or metric missing from the results.
- D4: hyperparameter or configuration sweeps reported on the test data, with no separate validation set, are `some`.
- `own_benchmark` = `yes` only if **all** the main evaluation data was built by the same authors (from their own
  testbed, synthetic generation or a dataset they released). Production incidents of the authors' company used as test
  data are `no` (that is production data, handled by the evaluation setting). Mixed own + external data is `no`. A dataset the authors assembled and labelled
  themselves from public raw logs or traces counts as their own (`yes`).
- Read each text to the end. Long files need several Read calls with offset/limit; do not stop after the method section.
- `confidence`: `high`, `medium` or `low` for the study as a whole.

Output: write `rob_batch_NN_out.jsonl` next to the batch file, one JSON object per line, one line per study, in this form:

```json
{"record_id": "...", "D2": {"j": "low", "evidence": "..."}, "D3": {"j": "some", "evidence": "..."},
 "D4": {"j": "some", "evidence": "not reported: split between few-shot examples and test incidents"},
 "D5": {"j": "high", "evidence": "..."}, "own_benchmark": {"v": "no", "evidence": "..."}, "confidence": "medium"}
```

Write nothing else to disk. Do not edit any other file. Full texts are copyrighted: never copy them anywhere.
