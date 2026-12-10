"""Replay the price error from CORD-v2 train row 197 with a source reader."""

import argparse

from cord_one_fault import Check, PLACE, mask, normalized, review_digits
from cord_rounding import rounding_aware


# The source prices are visible only to the reviewer in this walkthrough.
PRINTED_PRICES = (25_455, 40_909, 909)
OBSERVED_CHECKS = (
    Check('product', 0, 20_455, 1),
    Check('product', 1, 20_455, 2),
    Check('product', 2, 909, 1),
)


def run(ask):
    fixed, lower = mask(PRINTED_PRICES, PLACE)
    domains = tuple((0, 0) if bound is None else (bound, 9) for bound in lower)
    print('CORD-v2 train row 197 · one corrupted unit price\n')
    print('Line   Observed unit price   Quantity   Visible line price')
    for row, check in enumerate(OBSERVED_CHECKS):
        visible = f'{fixed[row]:,}'
        if lower[row] is not None:
            visible = visible[:-5] + '?,' + visible[-3:]
        print(f'{row + 1:>4} {check.value:>21,} {check.quantity:>10} {visible:>20}')

    policies = (
        ('Exact products', normalized(OBSERVED_CHECKS, fixed)),
        ('Rounding-aware products', rounding_aware(OBSERVED_CHECKS, fixed, domains)),
    )
    for name, targets in policies:
        print(f'\n{name}')

        def read_digit(row):
            digit = ask(row)
            print(f'  Reviewed line {row + 1} · thousands digit {digit}')
            return digit

        digits, reads = review_digits(domains, targets, read_digit, budget=1)
        prices = tuple(base + digit * PLACE for base, digit in zip(fixed, digits))
        print('  Released prices ' + ' / '.join(f'{price:,}' for price in prices) + ' IDR')
        correct = sum(price == printed for price, printed in zip(prices, PRINTED_PRICES))
        print(f'  {correct}/{len(PRINTED_PRICES)} exact · {reads} digit read(s)')
    print('\nPrinted prices ' + ' / '.join(f'{price:,}' for price in PRINTED_PRICES) + ' IDR')


def ask_manually(row):
    while True:
        reply = input(f'  Enter the printed thousands digit for line {row + 1}: ').strip()
        if len(reply) == 1 and reply in '0123456789':
            return int(reply)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manual', action='store_true',
                        help='type requested digits from the printed source')
    args = parser.parse_args()
    run(ask_manually if args.manual else lambda row: PRINTED_PRICES[row] // PLACE % 10)


if __name__ == '__main__':
    main()
