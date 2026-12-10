# Rounding-aware review recovered every price in the paired replay

On 10,034 single-number substitutions in CORD-v2 annotations, allowing for
printed unit-price rounding recovered all 30,634 line prices with 14,953
simulated digit reads. The previous one-failure policy missed 18 prices and
used 14,993 reads on those same cases. Full review used 29,221 reads.
Rounding-aware review saved 48.8% relative to full review.

| Policy | Exact price lists / 10,034 | Exact line prices / 30,634 | Digit reads |
| --- | ---: | ---: | ---: |
| Full review | 10,034 | 30,634 | 29,221 |
| Zero failed checks allowed | 7,595 | 28,166 | 21,259 |
| One failed check allowed | 10,016 | 30,616 | 14,993 |
| Two failed checks allowed | 10,034 | 30,634 | 27,811 |
| **Rounding-aware, one failure allowed** | **10,034** | **30,634** | **14,953** |
| Skip impossible checks, one further failure allowed | 10,034 | 30,634 | 22,896 |
| Rounding-aware and skip impossible checks | 10,034 | 30,634 | 22,878 |

On the 950 unmodified receipts, every rounding-aware price list was exact.
The rounding-aware policy used 2,113 reads compared with 2,111 for the old
one-failure policy and 2,273 for full review.

Train row 197 shows how a 1 IDR difference can change which digit gets
verified. A printed item costs 40,909 IDR and lists quantity 2 at 20,455 IDR
each. Its product is 40,910 IDR. Meanwhile another item's unit price is
corrupted from 25,455 to 20,455 IDR. Treating the first equation as exact
consumes the one-failure allowance. The old policy reads one digit and
releases the wrong 20,455 IDR price. The rounding-aware policy reads one
digit and recovers the printed 25,455 IDR. Ignoring impossible equations
also recovers it with two reads.

If a printed unit price is rounded to the nearest rupiah, the exact line
amount can differ from quantity times printed unit price by up to half
the quantity in rupiah. Round-aware checks retain any masked digit that fits
that interval. A check with several compatible digits is conservatively
omitted. A check with no compatible digit still counts as a failure. The
reviewer sees every candidate price list consistent with the mask and at
most one failed retained check. A unique list is correct under that model
if the mask includes the true prices and the simulated reads are correct.
A second retained failure can exclude the true list.

## Replay

The [protocol](cord_rounding_protocol.md) preceded the scored comparison.
These are the same [CORD-v2](https://github.com/clovaai/cord) annotations and
substitutions used in the previous replay, including the receipts that
motivated this change. Every call in the table is a simulated source digit
read. The replay uses annotated field roles and masks one digit of eligible
parent prices. The exact fields scored here are parent line prices.

    base=https://huggingface.co/datasets/christinamaria/cord-v2-ocr/resolve/5554b616668b0c32e77373e028e213ab0f9e7378
    for split in train validation test; do
      curl -fsSL "$base/$split.jsonl" -o "/tmp/$split.jsonl" || exit
    done
    python3 cord_rounding.py /tmp/train.jsonl /tmp/validation.jsonl /tmp/test.jsonl

The [replay output](cord_rounding_results.json) retains the input hashes,
exclusions, counts and original policy's failure examples.

## Judge walkthrough

Run the source-reader walkthrough from the repository root. It packages the
three line prices and the recorded perturbation from row 197, so it needs
no downloads or provider credentials.

    python3 receipt_walkthrough.py

The exact-product policy asks for the thousands digit of line 2, gets 0,
and releases 20,455 IDR for line 1. The rounding-aware policy asks for the
thousands digit of line 1, gets 5, and releases 25,455 IDR. Both make one
source read. Add the option `--manual` to supply the answers at the prompts.

The separate [adjacent-digit swap replay](cord_transposition_result.md)
checks how both policies handle another family of input errors.
