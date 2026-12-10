"""Compare rounding-aware checks and pre-review removal of impossible checks."""

import argparse
import json
from pathlib import Path

from cord_one_fault import PLACE, digit_target, normalized, replay


def rounding_aware(checks, fixed, domains):
    targets = []
    for check in checks:
        if check.row is None:
            targets.append((None, digit_target(check.target, sum(fixed))))
            continue
        lo, hi = domains[check.row]
        if check.quantity is None:
            targets.append((check.row, digit_target(check.target, fixed[check.row])))
            continue
        compatible = [
            digit for digit in range(lo, hi + 1)
            if 2 * abs(fixed[check.row] + PLACE * digit - check.target) <= check.quantity
        ]
        if len(compatible) <= 1:
            targets.append((check.row, next(iter(compatible), None)))
    return targets


def possible_only(checks, domains):
    sum_lo = sum(lo for lo, _ in domains)
    sum_hi = sum(hi for _, hi in domains)
    possible = []
    for row, digit in checks:
        lo, hi = (sum_lo, sum_hi) if row is None else domains[row]
        if digit is not None and lo <= digit <= hi:
            possible.append((row, digit))
    return possible


def skip_impossible(checks, fixed, domains):
    return possible_only(normalized(checks, fixed), domains)


def round_and_skip(checks, fixed, domains):
    return possible_only(rounding_aware(checks, fixed, domains), domains)


POLICIES = (
    ('rounding', rounding_aware),
    ('skip_impossible', skip_impossible),
    ('round_and_skip', round_and_skip),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', nargs='+', type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.inputs, POLICIES), indent=2))


if __name__ == '__main__':
    main()
