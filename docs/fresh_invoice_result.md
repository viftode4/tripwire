# Fresh-split check: two changed fields on 354 invoice receipts

Data: mychen76/invoices-and-receipts_ocr_v1 (rows 0-399, never used for the CORD policy).
Synthetic invoices, not scanned receipts. Protocol: work/fresh-invoices/PROTOCOL.md, Amendment 2
(sha256 81507f86...). Script: work/fresh-invoices/score_fresh.py. Counts: docs/fresh_invoice_scored.json
(sha256 prefix 18fd801353136ac2).

| Budget (checks allowed to be wrong) | Variants | Variants with a wrong released line | Wrong lines released | Digit reads |
| --- | ---: | ---: | ---: | ---: |
| 0 | 1,422 | 1,422 | 1,422 | 0 |
| 1 | 1,422 | 1,422 | 1,422 | 0 |
| 2 | 1,422 | **0** | **0** | 6,051 (full review 6,756, 10.4% fewer) |

Joint criterion (Amendment 2): variants nonzero (pass); budget 1 releases wrong lines (pass, positive control);
budget 2 releases zero (pass); savings at least 10% (pass, 10.44%, narrowly); generator separate from the
policy's checks (the policy never sees the delta).

Scored set: 354 receipts. Excluded as stratum: 5 subtotal mismatches, 1 receipt with an off line (exact cents).

## Caveats, stated before anyone relies on the number

- Zero is structural for this generator. Each variant has exactly two rejecting checks (the mutated line and
  the subtotal), and budget 2 omits both. A zero here says the policy is sound for this generator, not for
  real OCR errors. The think answer warned about this (commons/think/20261215-2053-zyrelyx-hack.md).
- The policy function is the CORD code, imported unchanged. Its regression on CORD (84 / 0 / 541) is in
  work/fresh-invoices/regression_cord_two_fault.json.
- Honesty about the run: an earlier dry run (same script, before the off-line stratum was applied) gave 1,427
  variants and 4 wrong at budget 2, all from one receipt with an off line. That receipt is a stratum under
  Amendment 2, so the scorer was changed to exclude it. The variant count 1,422 and the zero are from the run
  after that change. The change was made after seeing the dry-run counts; record it as a correction, not a
  pre-declared count.
- offhost refused the run (vlad-kit disk low, 657 MB free). The run was local, about ten seconds.
- Predicting the last digit as 0 is right on 44.8% of lines. This result says nothing about prediction.
