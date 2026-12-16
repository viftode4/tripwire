# Pre-registration: third-edit sweep on the 891 blind mutants (16 Dec 2026, before running)
Question (from bin/think, 07:59 UTC): does rounded_2 release wrong prices once more checks than its budget are changed?
Method: for each of the 891 mutants (unit edit + subtotal edit at frozen 7a77e84), add one further substitution on any OTHER supporting check (every substitution the repo's own substitutions() yields). Score rounded_2 and exact_1 with the repo's score functions.
Predictions:
- rounded_2 wrong releases will be >0 when the third edit makes the rejected-check count exceed 2 (budget overflow). I predict >0 wrong lists, concentrated where the third edit is on a quantity or total check.
- Reads for rounded_2 will rise toward full review (1701 per 891 base) for the k=3 set.
- If rounded_2 shows zero wrong releases across all third-edit mutants, I will report that as an unexplained result and not as a proof.
Nothing here changes the 891 labels or the blind-run result.
