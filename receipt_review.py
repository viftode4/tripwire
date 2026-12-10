"""Measure targeted review of unit-price digits under exact arithmetic."""

from collections import Counter
from functools import cache
import json
import random

from ambiguity_bench import build_case, reconcile


def possible_prices(quantities, prefixes, subtotal):
    """Enumerate assignments with the observed prefixes and exact subtotal."""
    balance = subtotal - sum(q * p for q, p in zip(quantities, prefixes))
    max_balance = tuple(9 * sum(quantities[row:]) for row in range(len(quantities)))

    @cache
    def suffixes(row, remaining):
        if not 0 <= remaining <= max_balance[row]:
            return ()
        quantity = quantities[row]
        if row == len(quantities) - 1:
            digit, remainder = divmod(remaining, quantity)
            return () if remainder else ((prefixes[row] + digit,),)
        return tuple(
            (prefixes[row] + digit, *tail)
            for digit in range(10)
            for tail in suffixes(row + 1, remaining - digit * quantity)
        )

    return suffixes(0, balance)


def next_row(candidates, policy):
    """Pick a differing row using only the currently feasible assignments."""
    varying_rows = []
    for row, prices in enumerate(zip(*candidates)):
        buckets = Counter(prices)
        if len(buckets) > 1:
            varying_rows.append((row, max(buckets.values())))
    if policy == "first":
        return varying_rows[0][0]
    # Minimize the largest subset that can survive one trusted answer.
    return min(varying_rows, key=lambda pair: pair[1])[0]


def resolve(candidates, read_digit, policy):
    """Return one assignment or abstain when the observations contradict it."""
    reviewed = 0
    while len(candidates) > 1:
        row = next_row(candidates, policy)
        digit = read_digit(row)
        reviewed += 1
        candidates = [candidate for candidate in candidates if candidate[row] % 10 == digit]
    return (candidates[0] if candidates else None), reviewed


def fixture(seed):
    quantities, alternatives, subtotal, truth = build_case(seed, omit_true_price=True)
    prefixes = tuple(row[0] // 10 * 10 for row in alternatives)
    return quantities, prefixes, subtotal, truth


def measure(n, start_seed):
    policies = ("first", "balanced")
    results = {policy: Counter() for policy in policies}
    review_all = 0
    for seed in range(start_seed, start_seed + n):
        quantities, prefixes, subtotal, truth = fixture(seed)
        candidates = possible_prices(quantities, prefixes, subtotal)
        assert candidates and truth in candidates
        review_all += len(truth)
        digits = tuple(price % 10 for price in truth)
        for policy in policies:
            # Simulated review reveals the true final digit of the chosen row.
            result, reviewed = resolve(candidates, digits.__getitem__, policy)
            counts = results[policy]
            counts["exact" if result == truth else "wrong"] += 1
            counts["digits_reviewed"] += reviewed
            counts[f"receipts_reviewing_{reviewed}_digits"] += 1
    return {"receipts": n, "start_seed": start_seed, "review_all_digits": review_all,
            **{name: dict(sorted(counts.items())) for name, counts in results.items()}}


def stress(n, start_seed):
    """Compare trusting a wrong subtotal with representing its uncertainty."""
    exact_subtotal = Counter()
    subtotal_interval = Counter()
    review_all = 0
    for seed in range(start_seed, start_seed + n):
        quantities, prefixes, subtotal, truth = fixture(seed)
        offset = random.Random(f"receipt-subtotal-error:{seed}").choice((-1, 1))
        observed = subtotal + offset
        review_all += len(truth)
        digits = tuple(price % 10 for price in truth)
        for radius, counts in ((0, exact_subtotal), (1, subtotal_interval)):
            candidates = [
                prices
                for target in range(observed - radius, observed + radius + 1)
                for prices in possible_prices(quantities, prefixes, target)
            ]
            result, reviewed = resolve(candidates, digits.__getitem__, "balanced")
            outcome = "exact" if result == truth else "wrong"
            if result is None:
                outcome = "abstained"
            counts[outcome] += 1
            counts["digits_reviewed"] += reviewed
    return {"receipts": n, "start_seed": start_seed, "subtotal_error_cents": [-1, 1],
            "review_all_digits": review_all, "trust_observed_subtotal": dict(exact_subtotal),
            "allow_one_cent_subtotal_error": dict(subtotal_interval)}


def one_omission_candidates(quantities, alternatives, subtotal):
    """Include assignments using an unlisted digit in at most one row."""
    candidates = reconcile(quantities, alternatives, subtotal)
    for row, choices in enumerate(alternatives):
        prefix = choices[0] // 10 * 10
        expanded = alternatives.copy()
        expanded[row] = tuple(price for price in range(prefix, prefix + 10) if price not in choices)
        candidates.extend(reconcile(quantities, expanded, subtotal))
    return candidates


def measure_omission_budget(n, start_seed):
    one_omission = Counter()
    two_omissions = Counter()
    review_all = 0
    for seed in range(start_seed, start_seed + n):
        quantities, alternatives, subtotal, truth = build_case(seed, omit_true_price=True)
        digits = tuple(price % 10 for price in truth)
        review_all += len(truth)
        damaged = next(row for row, options in enumerate(alternatives) if truth[row] not in options)
        second = (damaged + 1) % len(truth)
        second_choices = alternatives.copy()
        prefix = truth[second] // 10 * 10
        distractor = next(price for price in range(prefix, prefix + 10)
                          if price not in alternatives[second])
        second_choices[second] = tuple(
            distractor if price == truth[second] else price for price in alternatives[second]
        )
        for choices, counts in ((alternatives, one_omission), (second_choices, two_omissions)):
            candidates = one_omission_candidates(quantities, choices, subtotal)
            result, reviewed = resolve(candidates, digits.__getitem__, "balanced")
            outcome = "exact" if result == truth else "wrong"
            if result is None:
                outcome = "abstained"
            counts[outcome] += 1
            counts["digits_reviewed"] += reviewed
    return {"receipts": n, "start_seed": start_seed, "review_all_digits": review_all,
            "one_omission": dict(one_omission), "two_omissions": dict(two_omissions)}


if __name__ == "__main__":
    print(json.dumps({"reference": measure(1000, 0), "fresh_seeds": measure(1000, 1000),
                      "wrong_subtotal_fresh_seeds": stress(1000, 1000),
                      "one_omission_budget_fresh_seeds": measure_omission_budget(1000, 1000)},
                     indent=2))
