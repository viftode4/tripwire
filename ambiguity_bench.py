"""Replay OCR price alternatives against an independently legible subtotal."""
from collections import Counter
from itertools import product
import json
import random

from llm_bench import make_receipt


def build_case(seed, omit_true_price=False, expand_flagged_row=False):
    text, truth = make_receipt(seed)
    prices = tuple(round(unit_price * 100) for _, _, unit_price in truth["items"])
    quantities = tuple(quantity for _, quantity, _ in truth["items"])
    subtotal_text = text.splitlines()[-3].removeprefix("SUBTOTAL ")
    subtotal = int(subtotal_text.replace(".", ""))

    # Each row has an illegible final cents digit and no readable line total.
    # In the omission arm one row's OCR alternatives miss the actual digit.
    rng = random.Random(f"ocr-alternatives:{seed}")
    omission_rng = random.Random(f"ocr-omission:{seed}")
    omitted_row = omission_rng.randrange(len(prices)) if omit_true_price else None
    alternatives = []
    for row, price in enumerate(prices):
        prefix, digit = divmod(price, 10)
        other_digits = [other for other in range(10) if other != digit]
        distractor = rng.choice(other_digits)
        digits = [digit, distractor]
        rng.shuffle(digits)
        if row == omitted_row:
            replacement = omission_rng.choice([other for other in other_digits if other != distractor])
            digits[digits.index(digit)] = replacement
            if expand_flagged_row:
                # The last digit is unreadable. Keep every possibility while
                # trusting the observed prefix and the other rows' coverage.
                digits = range(10)
        alternatives.append(tuple(prefix * 10 + digit for digit in digits))
    return quantities, alternatives, subtotal, prices


def reconcile(quantities, alternatives, subtotal):
    """Return all allocations consistent with the observed subtotal."""
    return [
        prices
        for prices in product(*alternatives)
        if sum(qty * price for qty, price in zip(quantities, prices)) == subtotal
    ]


def measure(n, omit_true_price=False, expand_flagged_row=False):
    counts = Counter()
    for seed in range(n):
        quantities, alternatives, subtotal, truth = build_case(
            seed, omit_true_price, expand_flagged_row
        )
        matches = reconcile(quantities, alternatives, subtotal)
        if not matches:
            counts["no_solution"] += 1
            continue
        if len(matches) == 1:
            outcome = "unique_exact" if matches[0] == truth else "unique_wrong"
        else:
            outcome = "ambiguous"
        counts[outcome] += 1
        if matches[0] == truth:
            counts["first_solution_exact"] += 1
        else:
            counts["first_solution_wrong"] += 1
    return {"n": n, **dict(sorted(counts.items()))}


if __name__ == "__main__":
    print(json.dumps({
        "true_price_in_every_row": measure(1000),
        "one_true_price_missing": measure(1000, omit_true_price=True),
        "known_unreadable_digit_expanded": measure(
            1000, omit_true_price=True, expand_flagged_row=True
        ),
    }, indent=2))
