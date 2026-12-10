# Receipt review when a supporting number is wrong

Tripwire treats each eligible `quantity × unit price` and each separately printed
subtotal or total as a check. It projects the possible price lists after
ignoring every allowed combination of failed checks. It infers a digit only
when all surviving possibilities agree after review. If no possibilities
survive, it asks for every digit the reviewer has yet to supply.

Each retained product fixes one digit. After applying products, a retained
sum restricts a box of integer digits. To find the possible values of one
digit, subtract the maximum and minimum sums of the other digits from the
target and intersect that interval with the digit's own bounds. Every
integer in the interval is attainable. If the true list is inside the
initial mask and violates at most the allowed number of checks, it survives
in at least one branch throughout review. That is the guarantee measured
here. Two fields copied from the same OCR read can fail together.

On 10,034 single-field substitutions, allowing one failed arithmetic check
cut simulated digit review by 48.7% and reduced wrong price lists from
2,439 to 18. The zero-wrong target missed. Allowing two failed checks yielded
zero wrong lists with 4.8% fewer checks than full review, below the 10% target.

| Allowed failed checks | Checks on 950 original receipts | Wrong lists | Checks on 10,034 substitutions | Wrong lists |
| ---: | ---: | ---: | ---: | ---: |
| Full digit review | 2,273 | 0 | 29,221 | 0 |
| 0 | 1,770 | 0 | 21,259 | 2,439 |
| 1 | 2,111 | 0 | 14,993 | 18 |
| 2, exploratory | 2,203 | 0 | 27,811 | 0 |

Every original receipt with usable line prices violated at most one included
check. After mutation, 50 cases violated two checks. All 18 wrong releases
from the one-failure policy came from this group. In train row 197, the
printed line price is 40,909 IDR although twice its 20,455 IDR unit price is
40,910 IDR. Changing a different line's unit price from 25,455 to 20,455 IDR
then causes a second violated check. The one-failure policy spends its
allowance on the 1 IDR mismatch and releases the wrong 20,455 IDR line
price. An impossible equation can consume the allowance and make the
remaining checks decisive, which helps explain why the perturbed cases
can save more reads than the originals.

The bounded-sum solver agreed with brute-force enumeration on 3,000
small cases across the three failure budgets. The table counts a wrong
release once per full list, regardless of how many digits were wrong.

## Replay

The [protocol](cord_one_fault_protocol.md) froze the zero- and one-failure
comparison before the replay. The two-failure comparison was added after the
first run. All three [CORD-v2](https://github.com/clovaai/cord) splits had already informed earlier work. The
experiment uses annotated field roles, deliberately masks the thousands
position in eligible line prices, and simulates a reviewer who reads digits
without error. Each mutation changes one existing digit in one supporting
number while preserving its width. The resulting frequency of failures
and review load are specific to this replay.

```sh
base=https://huggingface.co/datasets/christinamaria/cord-v2-ocr/resolve/5554b616668b0c32e77373e028e213ab0f9e7378
for split in train validation test; do
  curl -fsSL "$base/$split.jsonl" -o "/tmp/$split.jsonl" || exit
done
python3 cord_one_fault.py /tmp/train.jsonl /tmp/validation.jsonl /tmp/test.jsonl
```

[Counts, input hashes and failure witnesses](cord_one_fault_results.json).
