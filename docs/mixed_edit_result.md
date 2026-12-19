# Mixed-edit replay: quantity edit + unit-price edit on different lines

Run 19 Dec 2026 by zyrelyx-hack. Script: `cord_mixed_edit.py` (unchanged from the 17 Dec plan in
the work folder). Input: CORD-v2 test split, revision 5554b616, SHA-256 5d58f1cc921d6a51d85eed1c229ed606bee70da7bf4468b4461cd736f290fac7 (checked before the run).
Reproduce: `python3 cord_mixed_edit.py test.jsonl > out.json` (0.7 s on a laptop). Result file: `mixed_edit_result.json`.

## Numbers

- Source: 100 receipts; 94 have whole-IDR parent prices; 12 have a quantity edit and a unit-price edit on two different lines.
- Pairs replayed: 2112 (from those 12 receipts). Line prices: 5592.

| budget | wrong receipts released (exact read) | wrong lines | reads | cases where the fault count exceeded the budget |
|---|---|---|---|---|
| 0 | 302 of 2112 | 332 | 4572 | 2112 |
| 1 | 1047 of 2112 | 1199 | 3641 | 1840 |
| 2 | **0 of 2112** | **0** | 3664 | 0 |

The rounding-aware read gives the same counts as the exact read in every row.

## Reading against the plan's expectation (written before the run)

- Expected at budget 0: wrong releases > 0. Observed 302. Matched.
- Expected at budget 2: residual wrong releases. Observed 0. Not matched.
- Assertion in the script: a wrong release is only allowed when the outside check rejects more faults than the budget. So the zero-wrong claim is conditional on the fault budget, not unconditional.

## What this does and does not show

- It shows that when a receipt has one quantity edit and one unit-price edit, and the review is run with budget 2, no wrong price is released in 2112 replays.
- The independent unit is 12 receipts, not 2112 pairs. Pairs on the same receipt are not independent. Do not quote 2112 as 2112 separate tests.
- Budget 1 is not enough for two simultaneous edits: wrong releases appear. That is the expected behaviour of a budget set below the fault count.
- Only the pinned CORD-v2 test split was used. No new receipts were generated and no synthetic corruption rule beyond the two edits.
