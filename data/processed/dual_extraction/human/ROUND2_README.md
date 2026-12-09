# Adjudication, round 2: how to fill the sheet

- Aldiyar fills `round2_reviewer_A.csv`, Beka fills `round2_reviewer_B.csv`.
- Work independently and do not look at the other sheet. 33 papers appear in both sheets so that we can report how often the two of us agree.
- Each row is one field of one paper. The rows of a paper are next to each other, so open its PDF once (path in column `pdf`).

## Columns

- `claude`, `gemini`: what the two models extracted.
- `suggestion`: a third model's proposal with a quote from the paper. It is only a hint: check the quote in the PDF before you accept it.
- `final`: **your decision**. This is the only column you must fill.
- `comment`: optional, one short line, e.g. why you disagreed with the suggestion.

## What to write in `final`

| `field` | Allowed values in `final` |
|---|---|
| `ft_decision` | `INCLUDE IC`, or `EXCLUDE` plus a code: `EXCLUDE EC1` … `EXCLUDE EC7`, `EXCLUDE SECONDARY`, `EXCLUDE DUP` |
| `task`, `paradigm` | One value from `protocol/extraction_form.md` |
| `artefacts`, `production` | `yes` or `no` |
| `eval_setting` | The settings separated by `;`, then the main one in brackets. Example: `prod-replay;benchmark (prod-replay)`. The categories are defined in `protocol/evaluation_setting.md`. |

For an exclusion the criteria are in `protocol/screening_criteria.md`. If you agree with the suggestion, copy its value into `final`.

The `eval_setting` rows are papers where the model was unsure which evaluation setting applies. They are the new field that separates real production use from controlled tests and demos.

---

# Round 2b: what is left after the quick pass

The first pass was made quickly from the suggestions, so it counts only as a preliminary pass. Its 34 open rows and the second-reader check are handled like this:

1. **Resolved by rule (17 rows, no work for you)** in `round2_rule_resolutions.csv`:
   - `artefacts` = `yes` only if the paper links the authors' own code or data. Promises and third-party links do not count. This was checked by searching the full text.
   - The binary `production` field is replaced by `eval_setting`, so those disagreements no longer apply.
2. **Discussion (17 rows)** in `round2_discussion.csv`: Aldiyar and Beka decide each row **together** on a call, using the PDF and the quoted suggestion. Write the agreed value in `final`, for example `EXCLUDE EC2`, never just `EX`.
3. **Second-reader check (34 rows)** in `round2_recheck_A.csv` (Aldiyar, 19 rows) and `round2_recheck_B.csv` (Beka, 15 rows). These are a random 20% of the rows where the first pass accepted the suggestion. Each row goes to the author who did **not** do it in the first pass. Work alone and **open the PDF for every row**:
   - `quote_found` = `yes` if the quoted text is in the PDF and supports the value, `no` if not.
   - `final` = the correct value: copy the suggestion if it is right, otherwise write the correct value.
