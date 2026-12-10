"""Replay single-number substitutions in supporting CORD receipt fields."""

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
from itertools import chain, combinations
import json
from pathlib import Path

from cord_product_review import PLACE, QUANTITY, price_from_product
from cord_review import ADJUSTMENTS, REVISION, items, mask, whole_idr


@dataclass(frozen=True)
class Check:
    field: str
    row: int | None
    value: int
    quantity: int | None = None

    @property
    def target(self):
        return self.value if self.quantity is None else self.value * self.quantity


def supporting_checks(receipt, menu):
    checks = []
    for row, item in enumerate(menu):
        if price_from_product(item) is not None:
            quantity = int(QUANTITY.fullmatch(item['cnt'].strip())[1])
            unit = whole_idr(item['unitprice'].strip().removeprefix('@'))
            checks.append(Check('product', row, unit, quantity))

    groups = items(receipt.get('sub_total'))
    adjusted = any(item.keys() & ADJUSTMENTS or any(
        child.keys() & (ADJUSTMENTS | {'price'}) for child in items(item.get('sub'))
    ) for item in menu)
    if len(groups) == 1 and groups[0].keys() == {'subtotal_price'} and not (
        adjusted or receipt.get('void_menu')
    ):
        fields = [('subtotal_price', groups), ('total_price', items(receipt.get('total')))]
        for field, groups in fields:
            value = whole_idr(groups[0].get(field)) if len(groups) == 1 else None
            if value is not None:
                checks.append(Check(field, None, value))
    return checks


def hypothesis_ranges(domains, checks, skip):
    """Project a box of integer digits constrained by optional exact sums."""
    bounds = list(domains)
    checksum = None
    for index, (row, target) in enumerate(checks):
        if index in skip:
            continue
        if target is None:
            return None
        if row is None:
            if checksum is not None and checksum != target:
                return None
            checksum = target
        else:
            lower, upper = bounds[row]
            if not lower <= target <= upper:
                return None
            bounds[row] = (target, target)
    if checksum is None:
        return bounds
    min_sum = sum(lower for lower, _ in bounds)
    max_sum = sum(upper for _, upper in bounds)
    if not min_sum <= checksum <= max_sum:
        return None
    return [(max(lower, checksum - max_sum + upper), min(upper, checksum - min_sum + lower))
            for lower, upper in bounds]


def review(domains, checks, truth, budget):
    return review_digits(domains, checks, truth.__getitem__, budget)


def review_digits(domains, checks, read_digit, budget):
    """Call the source reader only for digits the checks cannot resolve."""
    domains = list(domains)
    omitted = tuple(chain.from_iterable(
        combinations(range(len(checks)), count)
        for count in range(min(budget, len(checks)) + 1)
    ))
    reads = 0
    while True:
        ranges = [bounds for skip in omitted
                  if (bounds := hypothesis_ranges(domains, checks, skip)) is not None]
        if not ranges:
            output = tuple(lo if lo == hi else read_digit(row)
                           for row, (lo, hi) in enumerate(domains))
            return output, reads + sum(lo != hi for lo, hi in domains)
        merged = [(min(lo for lo, _ in column), max(hi for _, hi in column))
                  for column in zip(*ranges)]
        row = next((index for index, (lo, hi) in enumerate(merged) if lo != hi), None)
        if row is None:
            return tuple(lo for lo, _ in merged), reads
        digit = read_digit(row)
        domains[row] = (digit, digit)
        reads += 1


def digit_target(amount, base):
    digit, remainder = divmod(amount - base, PLACE)
    return None if remainder else digit


def normalized(checks, fixed):
    base_sum = sum(fixed)
    return [(check.row, digit_target(check.target, base_sum if check.row is None else fixed[check.row]))
            for check in checks]


def replacements(value, place):
    if value < place:
        return
    digit = value // place % 10
    for other in range(10):
        replacement = value + place * (other - digit)
        if other != digit and replacement >= 0 and len(str(replacement)) == len(str(value)):
            yield replacement


def substitutions(check, replace=replacements):
    field = 'unitprice' if check.quantity is not None else check.field
    for value in replace(check.value, PLACE):
        yield field, value, Check(check.field, check.row, value, check.quantity)
    if check.quantity is not None:
        for quantity in replace(check.quantity, 1):
            if quantity > 0:
                yield 'cnt', quantity, Check(check.field, check.row, check.value, quantity)


def score(summary, wrong_examples, label, check_list, fixed, domains, truth, policies):
    checks = normalized(check_list, fixed)
    failed = sum(target != (sum(truth) if row is None else truth[row]) for row, target in checks)
    summary['cases'] += 1
    summary['review_all'] += sum(lo != hi for lo, hi in domains)
    summary['outside_one_failure_model'] += failed > 1
    if policies:
        summary['line_prices'] += len(truth)
    for budget in (0, 1, 2):
        output, reads = review(domains, checks, truth, budget)
        summary[f'checks_budget_{budget}'] += reads
        summary[f'wrong_budget_{budget}'] += output != truth
        assert output == truth or failed > budget
        if policies:
            summary[f'wrong_lines_budget_{budget}'] += sum(
                observed != expected for observed, expected in zip(output, truth)
            )
        if output != truth and len(wrong_examples[budget]) < 5:
            wrong_examples[budget].append(dict(label, failed=failed, truth=truth, output=output))

    for name, policy in policies:
        output, reads = review(domains, policy(check_list, fixed, domains), truth, 1)
        summary[f'checks_{name}'] += reads
        summary[f'wrong_{name}'] += output != truth
        summary[f'wrong_lines_{name}'] += sum(
            observed != expected for observed, expected in zip(output, truth)
        )


def replay(paths, policies=(), *, mutation_name='one_substitution', mutate=substitutions):
    summaries = {key: Counter() for key in ('clean', mutation_name)}
    wrong_examples = {key: [[], [], []] for key in summaries}
    excluded = Counter()
    hashes = {}
    for path in paths:
        content = path.read_bytes()
        hashes[path.name] = hashlib.sha256(content).hexdigest()
        for row, line in enumerate(content.splitlines()):
            receipt = json.loads(line)['gt_parse']
            menu = items(receipt.get('menu'))
            prices = tuple(whole_idr(item.get('price')) for item in menu)
            if not prices or None in prices:
                excluded[path.name] += 1
                continue
            fixed, lower = mask(prices, PLACE)
            domains = tuple((0, 0) if bound is None else (bound, 9) for bound in lower)
            truth = tuple((price - base) // PLACE for price, base in zip(prices, fixed))
            checks = supporting_checks(receipt, menu)
            label = dict(split=path.name, row=row)
            score(summaries['clean'], wrong_examples['clean'], label, checks, fixed, domains, truth, policies)
            for index, check in enumerate(checks):
                for field, value, replacement in mutate(check):
                    mutated = list(checks)
                    mutated[index] = replacement
                    detail = dict(label, line=check.row, field=field, replacement=value)
                    score(summaries[mutation_name], wrong_examples[mutation_name],
                          detail, mutated, fixed, domains, truth, policies)
    return dict(source_revision=REVISION, inputs=hashes, excluded=dict(excluded),
                summaries={key: dict(summary) for key, summary in summaries.items()},
                wrong_examples=wrong_examples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', nargs='+', type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.inputs), indent=2))


if __name__ == '__main__':
    main()
