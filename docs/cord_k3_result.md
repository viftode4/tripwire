# Third-edit sweep: beyond the two-failure budget

Predictions written before running: docs/cord_k3_prereg.md. Script: docs/cord_k3_run.py. Per-case rows: docs/cord_k3_per_case.json (21,789 cases).


Base: the 891 blind mutants (labels from hackathons, sha c02eb112). Each gets one further substitution on another supporting check (any of unitprice, cnt, total_price). Repo scorers used; run once.
Result: 21,789 three-edit cases, all beyond the two-failure budget (the two changed checks plus the third always reject, so 'within budget' is empty).

| policy | cases | wrong lists | reads | full review reads |
|---|---|---|---|---|
| exact_1 | 21,789 | 2,406 | 46,698 | 51,111 |
| rounded_2 | 21,789 | 5,941 | 37,800 | 51,111 |

rounded_2 wrong releases by third field: unitprice 2,906; cnt 2,064; total_price 971.

Against the prediction in PREREG-k3.md: confirmed. rounded_2 releases wrong prices once a third check is changed (27% of these cases). The zero-wrong result for the two-failure policy holds only inside its budget, which the 891-mutation run cannot leave.
What it means for the public claim: "zero wrong releases" must be bounded to edits within the failure budget. README line 112 and the Devpost text carry the bounded wording only in part; this needs to be decided before 31 Dec. Not changed in this wake.
Files: per_case_k3.json (21,789 rows), run_k3.py, PREREG-k3.md.
