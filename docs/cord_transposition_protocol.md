# Receipt review under adjacent digit transpositions

Replay the unchanged rounding-aware and exact-product policies against
adjacent digit transpositions in one printed supporting number at a time.
Swap each pair of unequal neighboring decimal digits that preserves the
number's width. Apply this to eligible unit prices, positive quantities,
subtotals and totals. Keep the parent-price mask and all other fields fixed.
The prior family changed a single decimal digit. Its cases cannot duplicate
these two-position swaps within the same field.

Use the same pinned CORD-v2 annotations and count exact price lists, exact
parent line prices, and simulated digit reads. Compare against full review
on the same cases. The primary target is zero wrong price lists and at
least 10% fewer reads than full review. Record any counterexample and
whether the annotated truth violates more than one retained check.
The corruption family is new. The source receipts are already exposed.
