# Recovering receipt prices from quantities, unit prices and totals

On the 800-receipt CORD-v2 train split, 761 receipts had usable top-level
line amounts. We held the split out of policy design and masked the
thousands digit in 1,856 line amounts. A simulated reviewer supplied any
digit the policy asked to see.

| Review policy | Digit checks | Checks saved | Wrong price lists |
| --- | ---: | ---: | ---: |
| Review every masked digit | 1,856 | 0% | 0 |
| Labeled subtotal | 1,370 | 26.2% | 5 |
| Prior agreement and adjustment screen | 1,747 | 5.9% | 0 |
| Quantity times unit price | 1,492 | 19.6% | 0 |
| Product plus screened subtotal | 1,440 | 22.4% | 0 |
| Product plus both add-on conventions | 1,136 | 38.8% | 2 |
| Also allow tax-inclusive line amounts, exploratory | 1,146 | 38.3% | 0 |

The [frozen protocol](cord_product_protocol.md) required a 25% reduction
with zero wrong lists. It missed that target. Commit `40081a5` froze
the policy before download. The first train run encountered a list-valued
quantity and stopped before scoring. Commit `ae1dfb4` made the
already-specified scalar parsing requirement explicit.

In train row 50, annotated line amounts of 20,000 and 13,000 add to the
33,000 total. The printed subtotal is 30,000 plus 3,000 tax. The frozen
union inferred 20,000 and 10,000. Row 632 has the same issue on a single
line, with a 22,000 amount, 20,000 subtotal and 2,000 tax.

The follow-up keeps the subtotal and grand total as possible targets when
the only adjustment is tax and the two amounts differ by exactly that tax.
It also keeps the priced-child alternatives for each target. This resolved
both train errors with ten additional digit reads. The same exploratory
policy scored 95/95 with 111 of 199 checks on validation and 94/94 with
140 of 218 checks on test. All three splits informed this line of work.
The tax result needs a fresh evaluation.

The replay gives the solver the annotated quantities, unit prices, other
digits, field roles and row groupings. A single incorrect unit price can
change only the missing digit and yield a wrong release. For example, with
quantity one, a 21,000 unit price is compatible with a masked 20,000
line amount and the product policy infers 21,000. A review check is a
simulated digit read. Actual OCR errors and end-to-end labor costs remain
unmeasured.

## Reproduce

Data are from [NAVER Clova CORD-v2](https://github.com/clovaai/cord)
through the [pinned text mirror](https://huggingface.co/datasets/christinamaria/cord-v2-ocr/tree/5554b616668b0c32e77373e028e213ab0f9e7378).
The receipt annotations are CC BY 4.0. SHA-256 hashes, counts and failure
rows are in [cord_product_results.json](cord_product_results.json).

```sh
base=https://huggingface.co/datasets/christinamaria/cord-v2-ocr/resolve/5554b616668b0c32e77373e028e213ab0f9e7378
curl -fsSL "$base/train.jsonl" -o /tmp/cord-train.jsonl
python3 cord_product_review.py /tmp/cord-train.jsonl
python3 cord_product_review.py --explore-tax /tmp/cord-train.jsonl
```
