"""Replay masked receipt-digit review on the public CORD-v2 annotations."""

import argparse
from collections import Counter
from functools import cache
import hashlib
import json
from pathlib import Path
import re


WHOLE_IDR = re.compile(
    r"(?:[0-9]+(?:[.,]00)?|[0-9]{1,3}(?:,[0-9]{3})+(?:\.00)?"
    r"|[0-9]{1,3}(?:\.[0-9]{3})+(?:,00)?)"
)
ADJUSTMENTS = {"discountprice", "itemsubtotal", "vatyn"}
REVISION = "5554b616668b0c32e77373e028e213ab0f9e7378"


def whole_idr(raw):
    if not isinstance(raw, str) or not WHOLE_IDR.fullmatch(raw.strip()):
        return None
    raw = raw.strip()
    if raw.endswith((".00", ",00")):
        raw = raw[:-3]
    return int(raw.replace(".", "").replace(",", ""))


def items(value):
    return value if isinstance(value, list) else [value] if isinstance(value, dict) else []


@cache
def completions(width8, width9, target):
    """Count bounded sums of digits translated to start at zero."""
    if target < 0 or target > 8 * width8 + 9 * width9:
        return 0
    if width8:
        return sum(completions(width8 - 1, width9, target - digit) for digit in range(9))
    if width9:
        return sum(completions(0, width9 - 1, target - digit) for digit in range(10))
    return 1


def mask(prices, place):
    """Provide known amount characters and leading-digit bounds."""
    fixed = []
    lower = []
    for price in prices:
        digit = price // place % 10
        if price >= place or place == 1:
            fixed.append(price - place * digit)
            lower.append(int(place <= price < 10 * place))
        else:
            fixed.append(price)
            lower.append(None)
    return tuple(fixed), tuple(lower)


def review(fixed, lower, place, subtotal, read_digit):
    subtotals = () if subtotal is None else (subtotal,)
    return review_targets(fixed, lower, place, subtotals, read_digit)


def review_targets(fixed, lower, place, subtotals, read_digit):
    pending = {row: bound for row, bound in enumerate(lower) if bound is not None}
    prices = list(fixed)
    asked = []
    targets = set()
    for subtotal in subtotals:
        residual, remainder = divmod(subtotal - sum(fixed), place)
        if not remainder:
            targets.add(residual - sum(pending.values()))
    counts = Counter(pending.values())
    while pending:
        remaining = sum(completions(counts[1], counts[0], target) for target in targets)
        if not remaining:
            break
        branches = {}
        for bound in counts:
            if not counts[bound]:
                continue
            branches[bound] = tuple(
                sum(completions(counts[1] - int(bound == 1),
                                counts[0] - int(bound == 0), target - offset)
                    for target in targets)
                for offset in range(10 - bound)
            )
        row = min(pending, key=lambda row: max(branches[pending[row]]))
        bound = pending.pop(row)
        counts[bound] -= 1
        if remaining == 1:
            offset = branches[bound].index(1)
            digit = offset + bound
        else:
            digit = read_digit(row)
            asked.append(row)
        targets = {target - digit + bound for target in targets}
        prices[row] += place * digit
    fallback = bool(pending) or (bool(asked) and 0 not in targets)
    for row in pending:
        prices[row] += place * read_digit(row)
        asked.append(row)
    return tuple(prices), asked, fallback


def oracle_checks(prices, lower, place):
    """Minimum checks on a given truth vector when the subtotal is correct."""
    digits = [(price // place % 10, bound)
              for price, bound in zip(prices, lower) if bound is not None]
    if not digits:
        return 0
    return len(digits) - max(
        1, sum(digit == bound for digit, bound in digits),
        sum(digit == 9 for digit, _ in digits),
    )


def evaluate(receipt, row, place):
    menu = items(receipt.get("menu"))
    if not menu:
        return {"row": row, "excluded": "missing_menu"}
    prices = tuple(whole_idr(item.get("price")) for item in menu)
    if None in prices:
        return {"row": row, "excluded": "unparsed_line_amount"}
    subtotal_groups = items(receipt.get("sub_total"))
    total_groups = items(receipt.get("total"))
    subtotal = whole_idr(subtotal_groups[0].get("subtotal_price")) if len(subtotal_groups) == 1 else None
    total = whole_idr(total_groups[0].get("total_price")) if len(total_groups) == 1 else None
    line_adjusted = any(
        item.keys() & ADJUSTMENTS or
        any(sub.keys() & (ADJUSTMENTS | {"price"}) for sub in items(item.get("sub")))
        for item in menu
    )
    gated = (subtotal is not None and subtotal == total and
             subtotal_groups[0].keys() == {"subtotal_price"} and
             not line_adjusted and not receipt.get("void_menu"))
    fixed, lower = mask(prices, place)

    def read_digit(index):
        return prices[index] // place % 10

    result = {
        "row": row,
        "review_all": sum(bound is not None for bound in lower),
        "subtotal": "missing" if subtotal is None else "matches" if subtotal == sum(prices) else "differs",
        "agreed_unadjusted": gated,
        "oracle_checks": oracle_checks(prices, lower, place) if subtotal == sum(prices) else None,
    }
    for policy, checksum in (("printed_subtotal", subtotal), ("agreed_unadjusted_subtotal", subtotal if gated else None)):
        output, asked, fallback = review(fixed, lower, place, checksum, read_digit)
        result[policy] = {"checks": len(asked), "exact": output == prices, "fallback": fallback}
        if output != prices:
            result[policy].update(truth=prices, output=output, asked=asked, checksum=checksum)
    return result


def summarize(cases):
    included = [case for case in cases if "excluded" not in case]
    oracle_cases = [case for case in included if case["oracle_checks"] is not None]
    summary = {
        "receipts": len(cases),
        "evaluable": len(included),
        "excluded": dict(Counter(case["excluded"] for case in cases if "excluded" in case)),
        "no_masked_positions": sum(case["review_all"] == 0 for case in included),
        "subtotal": dict(Counter(case["subtotal"] for case in included)),
        "agreed_unadjusted": sum(case["agreed_unadjusted"] for case in included),
        "review_all": sum(case["review_all"] for case in included),
        "review_all_on_matches": sum(case["review_all"] for case in oracle_cases),
        "oracle_checks_on_matches": sum(case["oracle_checks"] for case in oracle_cases),
    }
    for policy in ("printed_subtotal", "agreed_unadjusted_subtotal"):
        exact = sum(case[policy]["exact"] for case in included)
        summary[policy] = {
            "checks": sum(case[policy]["checks"] for case in included),
            "exact": exact,
            "wrong": len(included) - exact,
            "fallback": sum(case[policy]["fallback"] for case in included),
        }
    return summary


def nested_audit(receipts):
    """Explore the split in accounting conventions for priced child items."""
    place = 1000
    cases = []
    for row, receipt in enumerate(receipts):
        menu = items(receipt.get("menu"))
        groups = items(receipt.get("sub_total"))
        if not menu or len(groups) != 1:
            continue
        parents = tuple(whole_idr(item.get("price")) for item in menu)
        children = [whole_idr(sub["price"]) for item in menu
                    for sub in items(item.get("sub")) if "price" in sub]
        subtotal = whole_idr(groups[0].get("subtotal_price"))
        if not children or subtotal is None or None in parents or None in children:
            continue
        adjusted = subtotal - sum(children)
        case = {
            "row": row, "parents": parents, "children": children, "subtotal": subtotal,
            "parent_sum_matches": sum(parents) == subtotal,
            "parent_and_child_sum_matches": sum(parents) == adjusted,
        }
        fixed, lower = mask(parents, place)

        def read_digit(index):
            return parents[index] // place % 10

        for policy, subtotals in (("parent_only", (subtotal,)),
                                  ("include_children", (adjusted,)),
                                  ("either_convention", (subtotal, adjusted))):
            output, asked, fallback = review_targets(fixed, lower, place, subtotals, read_digit)
            case[policy] = {"exact": output == parents, "checks": len(asked), "fallback": fallback}
        cases.append(case)
    return cases


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Pinned CORD-v2 OCR mirror JSONL")
    parser.add_argument("--nested-audit", action="store_true", help="Run the exploratory priced sub-item audit")
    args = parser.parse_args()
    content = args.input.read_bytes()
    receipts = [json.loads(line)["gt_parse"] for line in content.splitlines()]
    result = {"source_revision": REVISION, "input_sha256": hashlib.sha256(content).hexdigest()}
    if args.nested_audit:
        result["nested_audit"] = nested_audit(receipts)
        print(json.dumps(result, indent=2))
        return
    for place in (1000, 1):
        cases = [evaluate(receipt, row, place) for row, receipt in enumerate(receipts)]
        result[str(place)] = {"summary": summarize(cases), "cases": cases}
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
