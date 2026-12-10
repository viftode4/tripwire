# Two changed supporting fields on the CORD-v2 test split

Changing a unit price and a subtotal produced 891 variants across seven
receipts. With one failure allowed, the existing rounding-aware policy
released 84 wrong line prices. With two failures allowed, it released
every price correctly and used 541 fewer simulated source reads on the
same variants. The larger budget kept useful checks in play on cases
where the smaller budget found no feasible list and fell back to
reading every remaining digit.

| Policy | Exact lists / 891 | Exact line prices / 1,701 | Simulated digit reads |
| --- | ---: | ---: | ---: |
| Exact products, one failed check | 807 | 1,617 | 1,554 |
| Rounding-aware, one failed check | 807 | 1,617 | 1,554 |
| **Rounding-aware, two failed checks** | **891** | **1,701** | **1,013** |
| Full review | 891 | 1,701 | 1,701 |

The two-failure budget saved 40.4% of full review reads on the variants.
Both budgets got every clean control price right. The larger budget cost
two clean reads across 11 prices, compared with zero reads for the
one-failure budget.

In 300 variants the changed checks could both hold for the same
alternative and each rejected the printed prices. All 84 wrong releases
fell in this subset. It took 520 reads with the one-failure policy and
425 with the two-failure policy. In the first witness, CORD-v2 test row
3 (zero-based), the printed price is 11,000 IDR. Replacing the unit price
and subtotal with 10,000 IDR made the one-failure policy release
10,000 IDR without checking the source.

The seven receipts qualified because each had a mutable unit price and
a screened mutable subtotal. The input file contains 100 receipts, 94
with complete whole-IDR parent prices. Every mutated input had exactly
two rounded checks reject truth. The observed benefit applies to this
synthetic scenario on a previously examined split. Each receipt supplies
many related variants, and the results do not estimate the frequency of
production OCR failures.

## Reproduce

Use the pinned test download in the [rounding replay](cord_rounding_result.md).

    python3 cord_two_fault.py /tmp/test.jsonl

[Protocol frozen before scoring](cord_two_fault_protocol.md) ·
[Counts, input hash and witness](cord_two_fault_results.json)
