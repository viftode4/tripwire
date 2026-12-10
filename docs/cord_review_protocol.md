# CORD receipt review protocol

Question: Can arithmetic cut at least 25% of human checks of the thousands
digit on real receipt line amounts without releasing a wrong price list on
CORD-v2's 100-receipt test split? The unit of work is a digit check with a
simulated truthful reader. Use annotated field positions, price digits outside
the mask, and subtotal and total labels as supplied. No image inference, schema
extraction, timing, or cost claim.

Dataset: all rows from test.jsonl, text-only CORD-v2 mirror
christinamaria/cord-v2-ocr at 5554b616668b0c32e77373e028e213ab0f9e7378.
Use validation only to inspect the data shape and develop the replay. Use
menu.price as the extended line amount. A receipt is evaluable only if all
menu.price fields normalize to nonnegative whole IDR. Use untranslated digits
and ordinary three-digit comma or dot grouping, with optional zero cents.
Report exclusions. Use the thousands digit (1,000 IDR) as the primary mask,
and the ones digit as a denomination control. Mask only printed positions
and preserve a nonzero leading digit. Report any cases with no checks owed.

Compare checking every mask, trusting the labeled subtotal when parseable, and
trusting the subtotal only if the total has the same value and the receipt has
no additional subtotal fields, line adjustments or void rows. Both arithmetic
policies ask the question that minimizes the maximum number of feasible vectors
remaining, breaking ties in row order. They check all outstanding digits if
there is no checksum or the checksum is inconsistent with revealed digits.
Report exact lists, wrong lists, checks and fallbacks over all evaluable
receipts. Count each receipt equally in exactness and each masked digit equally
in check savings. Also report matched-subtotal frequency and the best possible
savings given the correct subtotal and an oracle choice of questions. That
oracle is a mathematical bound on this exercise, not a release policy.

Compare the masked-digit policies against review-all, the matched baseline. The
published ImageToTable benchmark measures OCR/field extraction on this split,
which is a different endpoint. Retain per-case counts, input checksum,
normalization rules and failed cases for independent replay.

Implementation details fixed on validation before fetching test. Presence of
`discountprice`, `itemsubtotal` or `vatyn` is a line adjustment marker,
and a nested sub-item with its own price is treated as an adjustment too.
Zero-based row numbers follow the mirror file. A fallback can follow earlier
questions and counts those questions once. The oracle is reported only on
checksum matches so it never assumes away a mismatch.
