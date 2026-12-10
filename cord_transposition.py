"""Replay a swap of adjacent digits in one supporting receipt field."""

import argparse
import json
from pathlib import Path

from cord_one_fault import replay, substitutions
from cord_rounding import POLICIES


def swapped_neighbors(value, _place):
    digits = str(value)
    for index, (left, right) in enumerate(zip(digits, digits[1:])):
        if left == right or (index == 0 and right == '0'):
            continue
        yield int(digits[:index] + right + left + digits[index + 2:])


def transpositions(check):
    return substitutions(check, swapped_neighbors)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', nargs='+', type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.inputs, POLICIES, mutation_name='one_transposition',
                            mutate=transpositions), indent=2))


if __name__ == '__main__':
    main()
