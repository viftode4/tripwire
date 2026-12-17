"""Repair-set measurement on CORD v2 gold stratum receipts (separate result; not the entry scorer).

Stratum (as in work/realocr-trial/run_trial_all.py): every menu line has cnt, unitprice and price;
cnt * unitprice == price on every line; sum of line prices == printed subtotal.

For each stratum receipt and each single injected edit (one field of one line, changed to a different
value), we list every single-field repair that makes the arithmetic consistent again. A repair is
(line, field, value) with field in {cnt, unit, price, subtotal}. Candidate values come from the
equations themselves, so the gold value is always among them; what we measure is how many candidates
survive and whether the survivors are the gold value.

Edit families:
  qty    cnt -> any other value in 1..20
  unit   unitprice -> any other value from one-digit substitutions of its digits
  price  price -> any other value from one-digit substitutions of its digits

Usage: python3 -I cord_repair_set.py FILE.parquet [FILE.parquet ...]
"""
import argparse
import json
from collections import Counter
from pathlib import Path


def num(s):
    if s is None:
        return None
    digits = ''.join(ch for ch in str(s) if ch.isdigit())
    return int(digits) if digits else None


def stratum(gp):
    """Return (lines, subtotal) if the receipt is in the arithmetic stratum, else None."""
    menu = [m for m in (gp.get('menu') or []) if isinstance(m, dict)]
    st = gp.get('sub_total') or {}
    if isinstance(st, list):
        st = next((x for x in st if isinstance(x, dict)), {})
    sub = num(st.get('subtotal_price')) if isinstance(st, dict) else None
    if not menu or sub is None:
        return None
    lines = []
    for m in menu:
        c, u, p = num(m.get('cnt')), num(m.get('unitprice')), num(m.get('price'))
        if c is None or u is None or p is None:
            return None
        lines.append((c, u, p))
    if any(c * u != p for c, u, p in lines) or sum(p for _, _, p in lines) != sub:
        return None
    return lines, sub


def consistent(lines, sub):
    return all(c * u == p for c, u, p in lines) and sum(p for _, _, p in lines) == sub


def repairs(lines, sub):
    """All single-field repairs (line, field, value) that restore consistency."""
    found = set()
    for j, (c, u, p) in enumerate(lines):
        for field, value in (('cnt', p // u if u and p % u == 0 else None),
                             ('unit', p // c if c and p % c == 0 else None),
                             ('price', c * u)):
            if value is None or value < 0:
                continue
            trial = list(lines)
            trial[j] = {'cnt': (value, u, p), 'unit': (c, value, p), 'price': (c, u, value)}[field]
            if consistent(trial, sub):
                found.add((j, field, value))
    trial_sub = sum(p for _, _, p in lines)
    if trial_sub != sub and consistent(lines, trial_sub):
        found.add((None, 'subtotal', trial_sub))
    return found


def one_digit_variants(value):
    s = str(value)
    for i, ch in enumerate(s):
        for d in '0123456789':
            if d != ch and not (i == 0 and d == '0' and len(s) > 1):
                yield int(s[:i] + d + s[i + 1:])


def edits(lines):
    for j, (c, u, p) in enumerate(lines):
        for v in range(1, 21):
            if v != c:
                yield j, 'cnt', v
        for v in one_digit_variants(u):
            yield j, 'unit', v
        for v in one_digit_variants(p):
            yield j, 'price', v


def apply(lines, j, field, value):
    trial = list(lines)
    c, u, p = trial[j]
    trial[j] = {'cnt': (value, u, p), 'unit': (c, value, p), 'price': (c, u, value)}[field]
    return trial


def measure(paths):
    import pyarrow.parquet as pq  # only needed to read the parquet shards
    stats = Counter()
    sizes = Counter()
    by_family = {'cnt': Counter(), 'unit': Counter(), 'price': Counter()}
    receipts = 0
    for path in paths:
        col = pq.read_table(path, columns=['ground_truth']).column(0)
        for raw in col:
            gp = json.loads(raw.as_py()).get('gt_parse', {})
            s = stratum(gp)
            if s is None:
                stats['skipped_stratum'] += 1
                continue
            lines, sub = s
            receipts += 1
            for j, field, value in edits(lines):
                faulty = apply(lines, j, field, value)
                # Repairs of the faulty receipt, measured against the gold value of the edited field.
                found = repairs(faulty, sub)
                gold = (j, field, lines[j][{'cnt': 0, 'unit': 1, 'price': 2}[field]])
                stats['edits'] += 1
                by_family[field][f'size_{min(len(found), 5)}'] += 1
                sizes[min(len(found), 5)] += 1
                if gold in found:
                    stats['gold_in_set'] += 1
                if found == {gold}:
                    stats['unique_and_correct'] += 1
                elif len(found) == 1:
                    stats['unique_and_wrong'] += 1
                if gold not in found:
                    # Only zero-valued lines can make the gold field unrecoverable from the
                    # equations (a zero unit or zero price makes the quantity unconstrained).
                    if 0 in (lines[j][1], lines[j][2]):
                        stats['gold_unrecoverable_zero_line'] += 1
                    else:
                        stats['gold_not_in_set'] += 1
    return dict(receipts=receipts, stats=dict(stats), set_size_hist=dict(sizes),
                by_family={k: dict(v) for k, v in by_family.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', nargs='+', type=Path)
    args = parser.parse_args()
    print(json.dumps(measure(args.inputs), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
