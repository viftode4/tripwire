# Separate rounding and impossible equations from suspect line items

Compare three policies on the exact CORD-v2 inputs, masks, and single-number
substitutions of the [one-fault replay](cord_one_fault_protocol.md).

- Allow one failed check as before, but accept a line amount compatible with a
  printed integer unit price rounded to the nearest rupiah. For quantity q and
  printed unit price u, an amount p qualifies when 2 × |p − q × u| ≤ q.
  Map this interval to the possible masked digits. Preserve singleton checks,
  treat empty intervals as failed checks, and omit non-singleton intervals
  conservatively.
- Drop checks that cannot hold for any completion of the initial visible
  digits. Allow one further failed check among the remaining equations. Keep
  mutually inconsistent checks if each is individually possible.
- Combine those changes.

Compare exact whole price lists, exact individual parent line prices, and simulated
digit reads on the same receipts. The target is zero wrong lists and at least 10%
fewer reads than full review on the substitution replay. Compare against both
previous failure budgets and report clean controls. All splits and failure
witnesses have been seen. This is a paired follow-up on exposed data.
