# Two supporting fields can agree on the wrong price

Freeze the entire 100-row CORD-v2 test annotation file at revision
`5554b616668b0c32e77373e028e213ab0f9e7378`, SHA-256
`5d58f1cc921d6a51d85eed1c229ed606bee70da7bf4468b4461cd736f290fac7`.
This is a fixed evaluation for a new corruption family on a split used
in earlier replays.

Use the existing whole-IDR parent price filter, thousands-digit mask,
supporting-check extraction and single-digit substitutions. Enroll a
receipt when it supplies at least one unit-price substitution and a
screened subtotal substitution. Enumerate their Cartesian product,
changing one unit price and the subtotal on each run. Keep all other
checks, including any total, and evaluate each enrolled receipt once
without changes as a control.

Define a subset before scoring. Both changed checks must reject the
annotated prices under rounding-aware normalization, and the two changed
checks taken together must admit a completion of the visible digits.
Membership uses only the changed checks, so a valid untouched check may
still expose the conflict.

On each input compare exact products with one failed check allowed,
rounding-aware products with one or two failed checks allowed, and review
of all masked digits. Report exact lists, exact individual parent prices,
simulated source reads and the number of cases outside each policy's
failure budget. Keep a reproducible wrong release if one occurs. Expect
the two-failure budget to eliminate wrong releases where at most two
rounding-aware checks reject truth. Check the observed cost against full
review and the one-failure policy. A clean receipt can already disagree
with a supporting check, so the two edits alone do not prove that the
truth fits the two-failure budget.

Counts describe this deterministic stress corpus. Multiple variants share
receipts, and these counts cannot estimate the prevalence of bad OCR in
production.
