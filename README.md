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
