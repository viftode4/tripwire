# Adjacent digit transpositions in receipt evidence

Swapping adjacent digits in one eligible supporting number produced 1,183
cases and 3,198 parent line prices. Both one-failure policies recovered every
price. Rounding-aware review used 1,058 simulated digit reads, 65.8% fewer
than full review and ten fewer than the exact-product policy.

| Policy | Exact price lists / 1,183 | Exact line prices / 3,198 | Digit reads |
| --- | ---: | ---: | ---: |
| Full review | 1,183 | 3,198 | 3,093 |
| Zero failed checks allowed | 1,183 | 3,198 | 3,093 |
| One failure allowed | 1,183 | 3,198 | 1,068 |
| **Rounding-aware, one failure allowed** | **1,183** | **3,198** | **1,058** |
| Two failures allowed | 1,183 | 3,198 | 2,593 |
| Skip impossible checks, one further failure allowed | 1,183 | 3,198 | 2,575 |
| Rounding-aware and skip impossible checks | 1,183 | 3,198 | 2,575 |

The mutated field was a unit price in 724 cases, a subtotal in 235, a total
in 222 and a quantity in two. In 1,163 cases, no completion of the visible
price digits could satisfy the changed equation exactly. With zero failures
allowed, contradictions sent the system to full review. The true list
violated two exact checks in eight cases and at most one rounding-aware
check in every case. The new family mostly tests how Tripwire handles
contradictory inputs. Both one-failure policies already scored perfectly
on it.

## Reproduce

Use the pinned downloads in the [rounding replay](cord_rounding_result.md),
then run the [pre-specified swap replay](cord_transposition_protocol.md).

    python3 cord_transposition.py /tmp/train.jsonl /tmp/validation.jsonl /tmp/test.jsonl

[Counts and input hashes](cord_transposition_results.json).
The input receipts are previously examined CORD-v2 annotations, and the
review calls are simulated. The mutation changes one field at a time.
