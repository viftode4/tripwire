"""Receipt verification workflow for the demo transports."""

from dataclasses import asdict

from cord_one_fault import Check, PLACE, mask, normalized, review_digits
from cord_rounding import rounding_aware
from receipt_walkthrough import OBSERVED_CHECKS, PRINTED_PRICES
from tripwire import Fault, Runtime, Step
from tripwire.runtime import FULL


FAULTS = ('none', 'timeout', 'invalid', 'offline')
POLICIES = {'exact': lambda checks, fixed, _domains: normalized(checks, fixed),
            'rounding': rounding_aware}


class ReviewNeeded(Exception):
    def __init__(self, row):
        self.row = row


def valid_evidence(evidence):
    if not isinstance(evidence, list) or len(evidence) != len(OBSERVED_CHECKS):
        return False
    return all(
        isinstance(check, dict)
        and check.keys() == {'field', 'row', 'value', 'quantity'}
        and check['field'] == 'product'
        and type(check['row']) is int and check['row'] == row
        and type(check['value']) is int and check['value'] >= 0
        and type(check['quantity']) is int and check['quantity'] > 0
        for row, check in enumerate(evidence)
    )


def run_receipt(fault, policy, mode, answers):
    fixed, lower = mask(PRINTED_PRICES, PLACE)
    domains = tuple((0, 0) if bound is None else (bound, 9) for bound in lower)
    runtime = Runtime(FULL)
    calls = 0

    def evidence():
        return [asdict(check) for check in OBSERVED_CHECKS]

    def primary():
        nonlocal calls
        calls += 1
        if fault == 'offline' or (fault == 'timeout' and calls == 1):
            raise Fault('timeout')
        if fault == 'invalid' and calls == 1:
            return []
        return evidence()

    def read_digit(row):
        if mode == 'manual' and str(row) not in answers:
            raise ReviewNeeded(row)
        lo, hi = domains[row]

        def source():
            if mode == 'manual':
                return answers[str(row)]
            return PRINTED_PRICES[row] // PLACE % 10

        return runtime.run_step(Step(f'read_line_{row + 1}', 'receipt_source', source,
                                     check=lambda digit: lo <= digit <= hi), ())

    def review(observed):
        checks = [Check(**check) for check in observed]
        targets = POLICIES[policy](checks, fixed, domains)
        try:
            digits, reads = review_digits(domains, targets, read_digit, budget=1)
        except ReviewNeeded as pending:
            return {'status': 'review_required', 'row': pending.row}
        prices = [base + PLACE * digit for base, digit in zip(fixed, digits)]
        return {'status': 'released', 'prices': prices, 'digit_reads': reads,
                'exact_lines': sum(a == b for a, b in zip(prices, PRINTED_PRICES))}

    result = runtime.run([
        Step('read_evidence', 'primary_reader', primary, check=valid_evidence,
             fallback=evidence),
        Step('review_prices', 'price_reconciliation', review, deps=('read_evidence',)),
    ])
    return {
        'ok': result.ok, 'error': result.error, 'review': result.outputs.get('review_prices'),
        'tool_calls': result.calls, 'trace': result.trace,
    }


def parse_run(body):
    if not isinstance(body, dict):
        raise ValueError('Expected a JSON object')
    fault, policy, mode = (body.get(key) for key in ('fault', 'policy', 'mode'))
    if (fault not in FAULTS or policy not in ('exact', 'rounding')
            or mode not in ('manual', 'simulated')):
        raise ValueError('Choose a listed fault, policy, and review mode')
    answers = body.get('answers', {})
    if not isinstance(answers, dict) or any(
        row not in ('0', '1') or type(digit) is not int or not 0 <= digit <= 9
        for row, digit in answers.items()
    ):
        raise ValueError('Enter a single thousands digit for the requested line')
    return run_receipt(fault, policy, mode, answers)
