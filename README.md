# tripwire

Fault-tolerant runtime for multi-step LLM agent pipelines: repair of malformed output, verification, retry, provider fallback, circuit breaker. Measured, not claimed.

## Results (reproducible)

**1. Chaos benchmark (`python3 bench.py`)** — 200 seeded 4-step tasks, deterministic stub model (disclosed), injected faults (rate limit, timeout, malformed JSON, tool error, wrong answer). Task success by fault rate:

| fault rate | naive | retry | full |
|---|---|---|---|
| 0.1 | .63 | .92 | 1.00 |
| 0.2 | .37 | .76 | 1.00 |
| 0.3 | .22 | .67 | .99 |
| 0.4 | .10 | .50 | .97 |

**2. Receipt extraction audit** — the original 48-case run matched the grand total within two cents and checked the number of items. On that score, naive passed 38/48 and full passed 47/48. The saved files from that run contain aggregates, so exact line-item accuracy for that run is unknown.

In a new paired run, both policies started from the same Groq GPT-OSS 120B
response. Exact scoring compares item names, quantities, unit prices, tax and
total. Line order is ignored and repeated rows are counted.

| Policy | Total and item count | Exact fields | Calls in that policy |
|---|---:|---:|---:|
| Naive | 24/25 | 23/25 | 25 |
| Full | 25/25 | 24/25 | 26 |

Both policies accepted one response that shortened the printed item name
`Eggs x12` to `Eggs`. Full recovered one other receipt with an extra model call.
The [first shard](docs/llm_exact_audit_groq12.jsonl) and
[continuation shard](docs/llm_exact_audit_groq36.jsonl) retain outputs and both
scores. The scored rows cover seeds 0–24. Groq returned HTTP 429 on the next
batch, so seeds 25–27 are recorded as interrupted and seeds 28–47 were unrun.
A fixed-layout reader passed all 48 original fixtures exactly with zero model
calls. The generated inputs contain clean, regular text.

```sh
python3 llm_bench.py 12 --primary groq --fallback groq --output /tmp/tripwire-replay.jsonl
```

**3. Ambiguous price replay (`python3 ambiguity_bench.py`)** — 1,000 synthetic
receipts, each with a readable subtotal and quantity but two alternatives for
the final digit of each unit price. Extended line amounts are unavailable.

| Price alternatives | Unique and correct | Unique and wrong | Multiple matches | No match |
|---|---:|---:|---:|---:|
| Include the true price in every row | 591 | 0 | 409 | 0 |
| Replace the true price in one row | 0 | 269 | 149 | 582 |
| Try all ten digits in the known damaged row | 162 | 0 | 838 | 0 |

With the true prices present, choosing the first matching assignment would
have returned 226 wrong receipts. Uniqueness removes those guesses in that
condition. The omission arm shows why a unique checksum match also needs
evidence that the correct price is represented among the alternatives.
Trying all ten digits restores that coverage in the flagged row. The third arm
is given the damaged row and a correct price prefix, and assumes the true digits
are present in all other rows. The simulated alternatives measure reconciliation
under those assumptions. OCR accuracy remains unmeasured.

**4. Targeted review (`python3 receipt_review.py`)** — keep all ten possible
final digits in every price with a readable prefix. Keep every price list
that fits the readable quantities and the subtotal. If several lists remain,
ask for one price digit from the source. Pick the row that leaves the
fewest surviving lists in the worst case, filter by the answer, and repeat.
Release prices only once a single list remains. An empty set calls for a
fresh reading of the source. A single list is correct whenever the true
list was in the starting set and every requested digit was read correctly.

The replay compares this rule with questioning the first unresolved row and
with reading every digit. It also tests two different assumptions that
can remove the true list: treating a one-cent subtotal error as exact, and
allowing one missing OCR candidate when two rows have omissions.

With the correct subtotal and all ten digits allowed per row, reviewing the
first unresolved row took 3,414 checks on the 1,000 fresh fixtures. Balancing
the remaining lists took 3,341 checks, 25.7% fewer than the 4,497 for full
review. Both policies recovered all 1,000 price lists. When the observed
subtotal was one cent off, trusting it produced 292 wrong releases and
708 abstentions. Allowing a one-cent subtotal error recovered all 1,000
with 3,538 checks, 21.3% below full review.

On the 1,000 fresh fixtures, allowing at most one missing candidate across
the receipt took 1,912 digit checks versus 4,497 for full review, a 57.5%
reduction, and resolved all 1,000 receipts exactly when one row omitted the
true digit. This arm considers every row as the possible omission. With a
second omitted digit, the same policy returned 401 wrong price lists and
abstained on 599. The omission bound must be justified by the input source
before applying that policy.

For seed 1009, reading $84.28 instead of $84.27 as the exact subtotal made the
checker ask about rows 3, 1, and 2, then infer a wrong price of $2.66 for the
last row. Allowing a one-cent error changed the questions to rows 3, 1, and 4.
The same three checks recovered the true $2.65 price.

Arithmetic constraints already appear in receipt restoration systems, including
the [NTIRE 2026 receipt challenge report](https://openaccess.thecvf.com/content/CVPR2026W/NTIRE/papers/Guan_NTIRE_2026_Challenge_on_End-to-End_Financial_Receipt_Restoration_and_Reasoning_CVPRW_2026_paper.pdf).
The [saved replay](docs/receipt_review_results.json) reports source digit
checks after arithmetic reconciliation. It uses synthetic receipts and
simulates each requested digit with the correct value.

**5. Rounding-aware receipt review** — on 10,034 paired single-number
substitutions in CORD-v2, the previous one-failure policy got 30,616 of
30,634 parent line prices exactly right with 14,993 simulated digit reads.
Allowing for rounded printed unit prices recovered all 30,634 with 14,953
reads, 48.8% fewer than full review. The paired replay uses annotated
fields and simulated reads. See the [policy, comparison and reproduction
commands](docs/cord_rounding_result.md).

Run `python3 receipt_walkthrough.py` to see which digit each policy requests
on the same failed receipt. The [adjacent-digit swap replay](docs/cord_transposition_result.md)
tests a separate family of corruption on the same annotated receipts.

**Fresh invoice split (not used for the CORD policy).** On 354 receipts from `mychen76/invoices-and-receipts_ocr_v1`, with one changed unit price and one changed subtotal, budget 2 released 0 wrong lines in 1,422 variants (edits within the two-failure budget only) and used 10.4% fewer digit reads than full review. Budget 1 released wrong lines in all of them. The zero is built into this generator (each variant has exactly two rejecting checks), so it is a soundness check on the policy, not a measured error rate. Limit: these checks reject inconsistent faults only. A self-consistent lie (a value and its total shifted by the same amount, so the sum check still passes) is accepted. On WildReceipt with a script-injected self-consistent lie, the full policy accepted 42 / 81 / 105 / 151 wrong totals of 344 at fault rates 0.1 / 0.2 / 0.3 / 0.4 (`consistent_result.json`, [issue 2](https://github.com/viftode4/tripwire/issues/2#issuecomment-8075922919)). Details, caveats and the one correction made during the run: [docs/fresh_invoice_result.md](docs/fresh_invoice_result.md).

**Real receipt totals under injected faults** — on 200 receipts sampled (seed 0)
from the 344 in WildReceipt whose annotated prices reconcile (item prices sum to
the subtotal, and subtotal plus tax and tips equals the total), the same
fault injector as `bench.py` gave these success rates:

| Fault rate | Naive | Retry | Full |
|---|---|---|---|
| 0.0 | 1.00 | 1.00 | 1.00 |
| 0.1 | 0.71 | 0.94 | 1.00 |
| 0.2 | 0.47 | 0.83 | 1.00 |
| 0.3 | 0.32 | 0.74 | 0.99 |
| 0.4 | 0.18 | 0.61 | 0.99 |

Caveat: WildReceipt's annotated text labels stand in for OCR, so this tests
orchestration on real receipt values, not OCR accuracy. The faults are
injected, not produced by a model. A separate run of the same script, in a
clean directory, printed the same numbers on 24 Dec 2026. Reproduce with
`python3 wild_receipt_bench.py DATA_DIR OUT_JSON`, where `DATA_DIR` holds the
extracted `train.txt` and `test.txt` from the WildReceipt tar. Code:
[wild_receipt_bench.py](wild_receipt_bench.py).

## Interactive receipt demo

[Open the interactive judge build](https://viftode4.github.io/tripwire/).

Run `python3 receipt_demo.py` and open the address printed by the server.
The browser shows actual runtime events as Tripwire retries or falls back,
requests a receipt digit, and releases a price list. The [setup and walkthrough](docs/live_receipt_demo.md)
describe the Docker build, fixture and fault controls.
