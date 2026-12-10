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


def subtotal_targets(receipt, menu, allow_tax_included=False):
    groups = items(receipt.get("sub_total"))
    if len(groups) != 1 or receipt.get("void_menu"):
        return ()
    subtotal = whole_idr(groups[0].get("subtotal_price"))
    if subtotal is None:
        return ()
    totals = items(receipt.get("total"))
    tax = whole_idr(groups[0].get("tax_price"))
    total = whole_idr(totals[0].get("total_price")) if len(totals) == 1 else None
    amounts = (subtotal,)
    if (allow_tax_included and groups[0].keys() == {"subtotal_price", "tax_price"}
            and tax and total == subtotal + tax):
        amounts += (total,)
    child_prices = [whole_idr(child["price"]) for item in menu
                    for child in items(item.get("sub")) if "price" in child]
    if None in child_prices:
        return amounts
    child_sum = sum(child_prices)
    return amounts + tuple(amount - child_sum for amount in amounts)


def evaluate_products(receipt, row, explore_tax=False):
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
    variants = dict(zip(POLICIES, ((), gated, targets), strict=True))
    if explore_tax:
        variants["products_and_either_subtotal_or_tax"] = subtotal_targets(receipt, menu, True)
    for policy, subtotals in variants.items():
        output, asked, fallback = review_targets(product_fixed, product_lower, PLACE, subtotals, read_digit)
        result = {"checks": len(asked), "exact": output == prices, "fallback": fallback}
        if output != prices:
            result.update(truth=prices, output=output, asked=asked, targets=subtotals)
        baseline[policy] = result
    return baseline


def replay(content, explore_tax=False):
    cases = [evaluate_products(json.loads(line)["gt_parse"], row, explore_tax)
             for row, line in enumerate(content.splitlines())]
    evaluated = [case for case in cases if "excluded" not in case]
    summary = {
        "receipts": len(cases),
        "evaluable": len(evaluated),
        "excluded": dict(Counter(case["excluded"] for case in cases if "excluded" in case)),
        "review_all": sum(case["review_all"] for case in evaluated),
        "product_digits_inferred": sum(len(case["product_rows"]) for case in evaluated),
    }
    policies = ("printed_subtotal", "agreed_unadjusted_subtotal", *POLICIES)
    if explore_tax:
        policies += ("products_and_either_subtotal_or_tax",)
    for policy in policies:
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
    parser.add_argument("--explore-tax", action="store_true", help="Include the post-test tax policy")
    args = parser.parse_args()
    print(json.dumps(replay(args.input.read_bytes(), args.explore_tax), indent=2))


if __name__ == "__main__":
    main()
