"""Measure masked-digit review with printed quantity and unit-price evidence."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from cord_review import ADJUSTMENTS, REVISION, evaluate, items, mask, review_targets, whole_idr


PLACE = 1000
QUANTITY = re.compile(r"([0-9]+)\s*[xX]?")
POLICIES = ("products", "products_and_gated_subtotal", "products_and_either_subtotal")


def price_from_product(item):
    if item.keys() & ADJUSTMENTS:
        return None
    if any(child.keys() & (ADJUSTMENTS | {"price"}) for child in items(item.get("sub"))):
        return None
    raw_quantity = item.get("cnt")
    raw_unit = item.get("unitprice")
    if not isinstance(raw_quantity, str) or not isinstance(raw_unit, str):
        return None
    match = QUANTITY.fullmatch(raw_quantity.strip())
    unit = whole_idr(raw_unit.strip().removeprefix("@"))
    if match is None or unit is None or int(match[1]) == 0:
        return None
    return int(match[1]) * unit


def subtotal_targets(receipt, menu):
    groups = items(receipt.get("sub_total"))
    if len(groups) != 1 or receipt.get("void_menu"):
        return ()
    subtotal = whole_idr(groups[0].get("subtotal_price"))
    if subtotal is None:
        return ()
    child_prices = [whole_idr(child["price"]) for item in menu
                    for child in items(item.get("sub")) if "price" in child]
    if None in child_prices:
        return (subtotal,)
    return (subtotal, subtotal - sum(child_prices))


def evaluate_products(receipt, row):
    baseline = evaluate(receipt, row, PLACE)
    if "excluded" in baseline:
        return baseline
    menu = items(receipt["menu"])
    prices = tuple(whole_idr(item["price"]) for item in menu)
    fixed, lower = mask(prices, PLACE)
    product_fixed = list(fixed)
    product_lower = list(lower)
    inferred = []
    for index, (item, bound) in enumerate(zip(menu, lower)):
        if bound is None:
            continue
        prediction = price_from_product(item)
        if prediction is None:
            continue
        digit, remainder = divmod(prediction - fixed[index], PLACE)
        if remainder == 0 and bound <= digit <= 9:
            product_fixed[index] = prediction
            product_lower[index] = None
            inferred.append(index)

    targets = subtotal_targets(receipt, menu)
    gated = targets[:1] if baseline["agreed_unadjusted"] else ()

    def read_digit(index):
        return prices[index] // PLACE % 10

    baseline["product_rows"] = inferred
    for policy, subtotals in zip(POLICIES, ((), gated, targets), strict=True):
        output, asked, fallback = review_targets(product_fixed, product_lower, PLACE, subtotals, read_digit)
        result = {"checks": len(asked), "exact": output == prices, "fallback": fallback}
        if output != prices:
            result.update(truth=prices, output=output, asked=asked, targets=subtotals)
        baseline[policy] = result
    return baseline


def replay(content):
    cases = [evaluate_products(json.loads(line)["gt_parse"], row)
             for row, line in enumerate(content.splitlines())]
    evaluated = [case for case in cases if "excluded" not in case]
    summary = {
        "receipts": len(cases),
        "evaluable": len(evaluated),
        "excluded": dict(Counter(case["excluded"] for case in cases if "excluded" in case)),
        "review_all": sum(case["review_all"] for case in evaluated),
        "product_digits_inferred": sum(len(case["product_rows"]) for case in evaluated),
    }
    for policy in ("printed_subtotal", "agreed_unadjusted_subtotal", *POLICIES):
        summary[policy] = {
            "checks": sum(case[policy]["checks"] for case in evaluated),
            "wrong": sum(not case[policy]["exact"] for case in evaluated),
        }
    return {
        "source_revision": REVISION,
        "input_sha256": hashlib.sha256(content).hexdigest(),
        "summary": summary,
        "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    args = parser.parse_args()
    print(json.dumps(replay(args.input.read_bytes()), indent=2))


if __name__ == "__main__":
    main()
