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

**2. Real LLM (`python3 llm_bench.py 48`)** — receipt text → structured JSON through free hosted models, judged by ground truth (synthetic receipts), not by the verifier. n=48: naive **38/48 = 79.2%** (48 calls), full **47/48 = 97.9%** (76 calls, 1.58x). An earlier n=12 run gave 91.7% vs 100% — too small to mean anything; raw files in `docs/`.

Limits: synthetic receipts, one task type, free-tier models; the verifier is arithmetic consistency, so it only helps tasks that have a checkable invariant.
