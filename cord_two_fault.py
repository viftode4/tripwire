"""Replay a changed unit price and subtotal on the pinned CORD-v2 test split."""

import argparse
from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path

from cord_one_fault import (
    PLACE, hypothesis_ranges, mask, normalized, review, substitutions, supporting_checks,
)
from cord_review import REVISION, items, whole_idr
from cord_rounding import rounding_aware


TEST_SHA256 = '5d58f1cc921d6a51d85eed1c229ed606bee70da7bf4468b4461cd736f290fac7'


def rejects(target, truth):
    row, digit = target
    expected = sum(truth) if row is None else truth[row]
    return digit != expected


def score(summary, domains, truth, exact, rounded):
    summary['cases'] += 1
    summary['line_prices'] += len(truth)
    summary['reads_full'] += sum(lo != hi for lo, hi in domains)
    outputs = {}
    for name, targets, budget in (
        ('exact_1', exact, 1),
        ('rounded_1', rounded, 1),
        ('rounded_2', rounded, 2),
    ):
        outside_budget = sum(rejects(target, truth) for target in targets) > budget
        prices, reads = review(domains, targets, truth, budget)
        wrong_lines = sum(got != expected for got, expected in zip(prices, truth))
        assert not wrong_lines or outside_budget
        summary[f'outside_{name}'] += outside_budget
        summary[f'wrong_lists_{name}'] += bool(wrong_lines)
        summary[f'wrong_lines_{name}'] += wrong_lines
        summary[f'reads_{name}'] += reads
        outputs[name] = (prices, reads)
    return outputs


def replay(path):
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != TEST_SHA256:
        raise ValueError('Input does not match the frozen CORD-v2 test file')
    clean, pairs, compatible = Counter(), Counter(), Counter()
    source = Counter()
    witnesses = {}
    for row, line in enumerate(content.splitlines()):
        source['rows'] += 1
        receipt = json.loads(line)['gt_parse']
        menu = items(receipt.get('menu'))
        prices = tuple(whole_idr(item.get('price')) for item in menu)
        if not prices or None in prices:
            continue
        source['whole_idr_parents'] += 1
        checks = supporting_checks(receipt, menu)
        unit_edits, subtotal_edits = [], []
        for index, check in enumerate(checks):
            for field, _, replacement in substitutions(check):
                if field == 'unitprice':
                    unit_edits.append((index, replacement))
                elif field == 'subtotal_price':
                    subtotal_edits.append((index, replacement))
        if not unit_edits or not subtotal_edits:
            continue
        source['enrolled'] += 1
        fixed, lower = mask(prices, PLACE)
        domains = tuple((0, 0) if bound is None else (bound, 9) for bound in lower)
        truth = tuple((price - base) // PLACE for price, base in zip(prices, fixed))
        score(clean, domains, truth, normalized(checks, fixed),
              rounding_aware(checks, fixed, domains))

        has_compatible_pair = False
        for (unit_index, unit), (subtotal_index, subtotal) in product(unit_edits, subtotal_edits):
            mutated = checks.copy()
            mutated[unit_index], mutated[subtotal_index] = unit, subtotal
            exact = normalized(mutated, fixed)
            rounded = rounding_aware(mutated, fixed, domains)
            outputs = score(pairs, domains, truth, exact, rounded)
            edits = rounding_aware([unit, subtotal], fixed, domains)
            agrees_on_alternative = (
                len(edits) == 2 and all(rejects(edit, truth) for edit in edits)
                and hypothesis_ranges(domains, edits, ()) is not None
            )
            if agrees_on_alternative:
                has_compatible_pair = True
                score(compatible, domains, truth, exact, rounded)

            for name, (digits, reads) in outputs.items():
                if digits == truth:
                    continue
                group = 'compatible' if agrees_on_alternative else 'other'
                witnesses.setdefault(f'{name}_{group}', {
                    'row': row,
                    'line': unit.row,
                    'quantity': unit.quantity,
                    'unit_price': [checks[unit_index].value, unit.value],
                    'subtotal': [checks[subtotal_index].value, subtotal.value],
                    'truth': prices,
                    'release': [base + PLACE * digit for base, digit in zip(fixed, digits)],
                    'reads': reads,
                })
        source['with_compatible_pair'] += has_compatible_pair
    return {
        'source_revision': REVISION,
        'test_sha256': TEST_SHA256,
        'source': dict(source),
        'clean': dict(clean),
        'all_pairs': dict(pairs),
        'compatible_pairs': dict(compatible),
        'witnesses': witnesses,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('test_annotations', type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.test_annotations), indent=2))


if __name__ == '__main__':
    main()
