"""Run the receipt fixture through Tripwire and serve its trace viewer."""

import argparse
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path

from cord_one_fault import Check, PLACE, mask, normalized, review_digits
from cord_rounding import rounding_aware
from receipt_walkthrough import OBSERVED_CHECKS, PRINTED_PRICES
from tripwire import Fault, Runtime, Step
from tripwire.runtime import FULL


ASSETS = Path(__file__).with_name('demo')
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


class Handler(BaseHTTPRequestHandler):
    def send_content(self, status, content_type, data):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def json(self, status, value):
        self.send_content(status, 'application/json', json.dumps(value).encode())

    def do_GET(self):
        assets = {
            '/': ('index.html', 'text/html; charset=utf-8'),
            '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
            '/style.css': ('style.css', 'text/css; charset=utf-8'),
        }
        asset = assets.get(self.path)
        if asset is None:
            self.send_error(404)
            return
        name, content_type = asset
        self.send_content(200, content_type, (ASSETS / name).read_bytes())

    def do_POST(self):
        if self.path != '/api/run':
            self.send_error(404)
            return
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 4096:
                raise ValueError('Expected a request body up to 4 KB')
            body = json.loads(self.rfile.read(size))
            self.json(200, parse_run(body))
        except ValueError as error:
            self.json(400, {'error': str(error)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8765)
    options = parser.parse_args()
    with ThreadingHTTPServer((options.host, options.port), Handler) as server:
        print(f'Tripwire listening on {options.host}:{options.port}', flush=True)
        server.serve_forever()


if __name__ == '__main__':
    main()
