"""Receipt verification workflow for the demo transports."""

from dataclasses import asdict
import re

from cord_one_fault import Check, PLACE, mask, normalized, review_digits
from cord_rounding import rounding_aware
from receipt_walkthrough import OBSERVED_CHECKS, PRINTED_PRICES
from tripwire import Fault, Runtime, Step
from tripwire.runtime import FULL


FAULTS = ('none', 'timeout', 'invalid', 'offline')
POLICIES = {'exact': lambda checks, fixed, _domains: normalized(checks, fixed),
            'rounding': rounding_aware}
NUMBER = r'(?:0|[1-9][0-9]{0,8})'
VISIBLE_PRICE = re.compile(rf'(?:{NUMBER}|(?:[1-9][0-9]{{0,4}})?\?[0-9]{{3}})')


class ReviewNeeded(Exception):
    def __init__(self, row):
        self.row = row


def valid_evidence(evidence, expected):
    if not isinstance(evidence, list) or len(evidence) != len(expected):
        return False
    return all(
        isinstance(check, dict)
        and check.keys() == {'field', 'row', 'value', 'quantity'}
        and check['field'] == original.field
        and type(check['row']) is type(original.row) and check['row'] == original.row
        and type(check['value']) is int and check['value'] >= 0
        and (check['quantity'] is None if original.quantity is None else
             type(check['quantity']) is int and check['quantity'] > 0)
        for check, original in zip(evidence, expected)
    )


def parse_receipt(receipt):
    if not isinstance(receipt, str) or len(receipt) > 600:
        raise ValueError('Enter up to 12 receipt lines and an optional subtotal')
    fixed, domains, checks = [], [], []
    subtotal = None
    for line in receipt.splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0].lower() == 'subtotal':
            if subtotal is not None or len(fields) != 2 or not re.fullmatch(NUMBER, fields[1]):
                raise ValueError('Enter at most one subtotal as “subtotal AMOUNT”')
            subtotal = int(fields[1])
            continue
        if (len(fields) != 3 or not all(re.fullmatch(NUMBER, value) for value in fields[:2])
                or not VISIBLE_PRICE.fullmatch(fields[2]) or int(fields[0]) == 0):
            raise ValueError('Use quantity, unit price, and visible line price on each line. Mask only the thousands digit.')
        quantity, unit = map(int, fields[:2])
        visible = fields[2]
        checks.append(Check('product', len(fixed), unit, quantity))
        fixed.append(int(visible.replace('?', '0')))
        domains.append((int(visible.startswith('?')), 9) if '?' in visible else (0, 0))
    if not 1 <= len(fixed) <= 12:
        raise ValueError('Enter between 1 and 12 receipt lines')
    if subtotal is not None:
        checks.append(Check('subtotal_price', None, subtotal))
    return fixed, domains, checks


def run_receipt(fault, policy, mode, answers, receipt=None, *, failure_budget=1):
    if type(failure_budget) is not int or failure_budget not in (1, 2):
        raise ValueError('Choose a failure budget of one or two checks')
    if receipt is None:
        fixed, lower = mask(PRINTED_PRICES, PLACE)
        domains = tuple((0, 0) if bound is None else (bound, 9) for bound in lower)
        observed_checks = OBSERVED_CHECKS
    else:
        if mode != 'manual':
            raise ValueError('Use manual source review for your own receipt')
        fixed, domains, observed_checks = parse_receipt(receipt)
    masked_rows = {str(index): lo for index, (lo, hi) in enumerate(domains) if lo != hi}
    if not isinstance(answers, dict) or any(
        row not in masked_rows or type(digit) is not int or not masked_rows[row] <= digit <= 9
        for row, digit in answers.items()
    ):
        raise ValueError('Enter a valid thousands digit for the requested line')
    runtime = Runtime(FULL)
    calls = 0

    def evidence():
        return [asdict(check) for check in observed_checks]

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
            digits, reads = review_digits(domains, targets, read_digit, budget=failure_budget)
        except ReviewNeeded as pending:
            return {'status': 'review_required', 'row': pending.row}
        prices = [base + PLACE * digit for base, digit in zip(fixed, digits)]
        result = {'status': 'released', 'prices': prices, 'digit_reads': reads}
        if receipt is None:
            result['exact_lines'] = sum(a == b for a, b in zip(prices, PRINTED_PRICES))
        return result

    result = runtime.run([
        Step('read_evidence', 'primary_reader', primary,
             check=lambda data: valid_evidence(data, observed_checks),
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
    return run_receipt(fault, policy, mode, body.get('answers', {}), body.get('receipt'),
                       failure_budget=body.get('failure_budget', 1))
