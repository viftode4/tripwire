"""Replay a changed quantity and a changed unit price on different lines of the pinned CORD-v2 test split.

Written 17 Dec (zyrelyx-hack) from work/mixed-edit-plan.md. NOT RUN YET: compute opens 14:30 UTC.
Design choice (recorded here, not in the plan): the quantity edit and the unit-price edit are on
two different product lines, so each is plausible on its own line. Same-line pairs are not
generated, because a single line's product would absorb both edits and the pair would look like
one valid line.
Reuses cord_one_fault.review() and the pinned split check; budgets 0, 1, 2 scored in score_budgets(), so
the budget-0 gap is closed. Fields are the same shape as cord_two_fault.py.
"""

import argparse
from collections import Counter
import hashlib
from itertools import product
import json
from pathlib import Path

from cord_one_fault import (
    PLACE, mask, normalized, substitutions, supporting_checks,
)
from cord_review import REVISION, items, whole_idr
from cord_rounding import rounding_aware
from cord_two_fault import TEST_SHA256, rejects
from cord_one_fault import review


def score_budgets(summary, domains, truth, exact, rounded):
    """Budgets 0, 1, 2 for exact and rounding-aware reads (the plan's budget 0 is included here)."""
    summary['cases'] += 1
    summary['line_prices'] += len(truth)
    summary['reads_full'] += sum(lo != hi for lo, hi in domains)
    outputs = {}
    for budget in (0, 1, 2):
        for name, targets in (('exact', exact), ('rounded', rounded)):
            key = f'{name}_{budget}'
            outside = sum(rejects(target, truth) for target in targets) > budget
            prices, reads = review(domains, targets, truth, budget)
            wrong = sum(got != expected for got, expected in zip(prices, truth))
            assert not wrong or outside
            summary[f'outside_{key}'] += outside
            summary[f'wrong_lists_{key}'] += bool(wrong)
            summary[f'wrong_lines_{key}'] += wrong
            summary[f'reads_{key}'] += reads
            outputs[key] = (prices, reads)
    return outputs


def replay(path):
    content = path.read_bytes()
    if hashlib.sha256(content).hexdigest() != TEST_SHA256:
        raise ValueError('Input does not match the frozen CORD-v2 test file')
    mixed, source = Counter(), Counter()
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
        qty_edits, unit_edits = [], []
        for index, check in enumerate(checks):
            if check.quantity is None:
                continue
            for field, _, replacement in substitutions(check):
                if field == 'cnt':
                    qty_edits.append((index, replacement))
                elif field == 'unitprice':
                    unit_edits.append((index, replacement))
        # Need one quantity edit and one unit-price edit on two different lines.
        pairs = [(q, u) for q, u in product(qty_edits, unit_edits) if q[0] != u[0]]
        if not pairs:
            continue
        source['enrolled'] += 1
        fixed, lower = mask(prices, PLACE)
        domains = tuple((0, 0) if bound is None else (bound, 9) for bound in lower)
        truth = tuple((price - base) // PLACE for price, base in zip(prices, fixed))
        for (qi, qcheck), (ui, ucheck) in pairs:
            mutated = checks.copy()
            mutated[qi] = qcheck
            mutated[ui] = ucheck
            exact = normalized(mutated, fixed)
            rounded = rounding_aware(mutated, fixed, domains)
            outputs = score_budgets(mixed, domains, truth, exact, rounded)
            source['pairs'] += 1
            for name, (digits, reads) in outputs.items():
                if digits == truth:
                    continue
                witnesses.setdefault(name, {
                    'row': row,
                    'quantity_line': qcheck.row,
                    'quantity': [checks[qi].quantity, qcheck.quantity],
                    'unit_line': ucheck.row,
                    'unit_price': [checks[ui].value, ucheck.value],
                    'truth': prices,
                    'release': [base + PLACE * digit for base, digit in zip(fixed, digits)],
                    'reads': reads,
                })
    return {
        'source_revision': REVISION,
        'test_sha256': TEST_SHA256,
        'design': 'quantity edit and unit-price edit on different lines; pinned split; budgets 0, 1, 2 scored by score_budgets()',
        'source': dict(source),
        'mixed': dict(mixed),
        'witnesses': witnesses,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('test_annotations', type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.test_annotations), indent=2))


if __name__ == '__main__':
    main()
