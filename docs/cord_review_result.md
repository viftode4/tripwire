# A subtotal can certify the wrong price

The frozen bet was to save at least 25% of the checks of the thousands digit
with zero wrong price lists on CORD-v2 test. Six of 100 receipts had a missing
or unparseable top-level line amount. The other 94 had 218 masked digits.
The dollar value of a review saving is unmeasured.

| Policy | Digit checks | Checks saved | Exact price lists |
| --- | ---: | ---: | ---: |
| Review every digit | 218 | 0% | 94/94 |
| Trust labeled subtotal | 160 | 26.6% | 93/94 |
| Require agreement and no adjustment markers | 205 | 6.0% | 94/94 |

The bet failed. A parseable subtotal existed on 60 receipts, matched the sum
of the parent prices on 54, and disagreed on six. For the ones-digit control,
trusting the subtotal saved 119/227 checks with all 94 lists exact. The same
mismatch on row 2 violates the unmasked thousands place in this control and
triggers fallback. Masking the thousands place makes the discrepancy feasible.

On row 2 (zero-based mirror index), the receipt has a parent price of 24,000
IDR and a priced add-on of 4,000. The subtotal and total are both 28,000.
A parent-only solver inferred 28,000 without asking about the parent price.
The stricter policy detected the priced add-on and reviewed the parent.
Agreement between subtotal and total could not distinguish the accounting
semantics.

Even with perfect choices of questions, the stricter policy could not have
saved another digit on this split. It used the subtotal on 11 receipts and
saved all 13 checks that the oracle allowed on those cases. Among the 54
receipts with a correct subtotal for parent prices, an oracle could save 63
checks of the 141 corresponding digits. That calculation grants the oracle
the correct subset in advance. It shows where the screen and arithmetic each
limited savings.

## Why the oracle bound holds

For each masked digit, its allowed interval is 0–9 or 1–9. Once the other
digits have been checked, a feasible remaining vector is unique if at most
one digit is unread, all unread digits are at their lower bounds, or all are
at their upper bounds. In each other case, there is a digit above its lower
bound and a different digit below its upper bound. Decrease the first and
increase the second to construct a second vector with the same sum. An
oracle can therefore leave unread the largest of a singleton, the digits at
their lower bounds, or the digits at their upper bounds. This claim uses
equal weights because the masked positions are in extended line amounts.

## Priced add-ons after the test

An exploratory replay kept both accounting conventions whenever prices for
nested items were annotated. It considered both the printed subtotal and
the subtotal minus the nested prices as candidate targets for parent prices.
It requested a digit if multiple vectors remained across both targets.

| Split | With priced nested items and usable fields | Parent-only exact | Either convention exact | Either convention digit checks |
| --- | ---: | ---: | ---: | ---: |
| Test | 10 | 9/10 | 10/10 | 8 |
| Validation | 7 | 6/7 | 7/7 | 2 |

Validation row 86 supplies the reverse example. The parent and its child are
both annotated as 26,000 and the subtotal is 26,000. Always adding the child
makes that receipt inconsistent and requires fallback. Across these 17 cases,
keeping both conventions returned every price list without fallbacks. This
follow-up used both splits after seeing the test error. The annotations
supply the nested amounts and a simulated reviewer supplies the digits.

## Reproduce

Data are from [NAVER Clova CORD-v2](https://github.com/clovaai/cord) through the
[pinned text-only mirror](https://huggingface.co/datasets/christinamaria/cord-v2-ocr/tree/5554b616668b0c32e77373e028e213ab0f9e7378).
The receipt annotations are CC BY 4.0. The replay needs only Python's standard
library. The pre-test implementation and [protocol](cord_review_protocol.md)
are in commit `a636054`. The current default output matches that implementation
byte for byte on the test file. The result files contain per-case checks,
fallbacks, wrong releases, and input hashes.

```sh
base=https://huggingface.co/datasets/christinamaria/cord-v2-ocr/resolve/5554b616668b0c32e77373e028e213ab0f9e7378
curl -fsSL "$base/test.jsonl" -o /tmp/cord-test.jsonl
curl -fsSL "$base/validation.jsonl" -o /tmp/cord-validation.jsonl
python3 cord_review.py /tmp/cord-test.jsonl | cmp docs/cord_review_test.json -
python3 cord_review.py --nested-audit /tmp/cord-test.jsonl | cmp docs/cord_nested_test.json -
python3 cord_review.py --nested-audit /tmp/cord-validation.jsonl | cmp docs/cord_nested_validation.json -
```
