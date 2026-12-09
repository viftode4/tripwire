"""Paired receipt extraction benchmark with coarse and exact scoring."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
import os
from pathlib import Path
import random
import subprocess
from threading import Event

from tripwire import Runtime, Step
from tripwire.runtime import NAIVE, FULL
from tripwire.faults import Fault

WORDS = ["Oat milk","Rye bread","Cheese 200g","Coffee beans","Olive oil","Tomatoes","Pasta","Eggs x12","Butter","Apples 1kg"]
def make_receipt(seed):
    r = random.Random(seed)
    items = [(r.choice(WORDS), r.randint(1,4), round(r.uniform(0.8,9.9),2)) for _ in range(r.randint(3,6))]
    sub = round(sum(q*p for _,q,p in items),2); tax = round(sub*0.09,2); total = round(sub+tax,2)
    lines = [f"{n}   {q} @ {p:.2f}   {q*p:.2f}" for n,q,p in items]
    text = f"STORE #{r.randint(100,999)}\n" + "\n".join(lines) + f"\nSUBTOTAL {sub:.2f}\nTAX 9% {tax:.2f}\nTOTAL {total:.2f}\n"
    return text, {"items": [(n,q,p) for n,q,p in items], "tax": tax, "total": total}

PROMPT = ("Extract this receipt as JSON only, no prose: "
          '{"items":[{"name":str,"qty":int,"unit_price":float}],"tax":float,"total":float}\n\nRECEIPT:\n')
def llm(text, provider, throttled):
    if throttled.is_set():
        raise Fault("benchmark_throttled")
    response = subprocess.run(
        ["freellm", "--providers", provider, "--max", "700", "--json"],
        input=PROMPT + text,
        capture_output=True,
        text=True,
        timeout=120,
        env={**os.environ, "SLIME_NAME": "zyrelyx-hack"},
    )
    if response.returncode != 0:
        if "http 429" in response.stderr:
            throttled.set()
            raise Fault("http_429")
        raise Fault("llm_unavailable")
    return json.loads(response.stdout)


def consistent(output):
    try:
        subtotal = sum(item["qty"] * item["unit_price"] for item in output["items"])
        return abs(subtotal + output["tax"] - output["total"]) < 0.02 and bool(output["items"])
    except (ArithmeticError, KeyError, TypeError):
        return False


def coarse_match(output, truth):
    try:
        return (abs(output["total"] - truth["total"]) < 0.02
                and len(output["items"]) == len(truth["items"]))
    except (ArithmeticError, KeyError, TypeError):
        return False


def amount(value):
    if type(value) not in (int, float):
        raise ValueError("Expected a JSON number")
    return Decimal(str(value))


def line_item(item):
    name, quantity, unit_price = item["name"], item["qty"], item["unit_price"]
    if not isinstance(name, str) or type(quantity) is not int:
        raise ValueError("Expected a string name and an integer quantity")
    return name, quantity, amount(unit_price)


def exact_match(output, truth):
    try:
        return (
            amount(output["total"]) == amount(truth["total"])
            and amount(output["tax"]) == amount(truth["tax"])
            and Counter(line_item(item) for item in output["items"])
            == Counter((name, qty, amount(price)) for name, qty, price in truth["items"])
        )
    except (ArithmeticError, KeyError, TypeError, ValueError):
        return False


def read_fixture_layout(text):
    """Zero-call control for the fixed layout of these clean fixtures."""
    _, *item_rows, _, tax_row, total_row = text.splitlines()
    items = []
    for row in item_rows:
        name, quantity_and_price, _ = row.split("   ")
        quantity, unit_price = quantity_and_price.split(" @ ")
        items.append({"name": name, "qty": int(quantity), "unit_price": float(unit_price)})
    return {
        "items": items,
        "tax": float(tax_row.removeprefix("TAX 9% ")),
        "total": float(total_row.removeprefix("TOTAL ")),
    }


def run_pair(seed, primary, fallback, throttled):
    text, truth = make_receipt(seed)
    attempts = []

    def request(provider):
        try:
            response = llm(text, provider, throttled)
        except (Fault, subprocess.TimeoutExpired) as error:
            kind = error.kind if isinstance(error, Fault) else "timeout"
            attempts.append({"provider": provider, "error": kind})
            raise Fault(kind) from error
        attempts.append(response)
        return response["text"]

    # Both policies see the same primary response or failure. FULL can make
    # further calls through the same provider chain as a standalone run.
    first_response = None
    first_fault = None
    try:
        first_response = request(primary)
    except Fault as error:
        first_fault = error

    def replay_first():
        if first_fault is not None:
            raise first_fault
        return first_response

    def full_primary():
        nonlocal first_pending
        if first_pending:
            first_pending = False
            return replay_first()
        return request(primary)

    first_pending = True
    naive = Runtime(NAIVE).run([Step("extract", "llm", replay_first)])
    full = Runtime(FULL).run([
        Step("extract", "llm", full_primary, check=consistent,
             fallback=lambda: request(fallback))
    ])

    row = {"seed": seed, "attempts": attempts}
    for policy, result in ((NAIVE, naive), (FULL, full)):
        output = result.outputs.get("extract")
        row[policy.name] = {
            "coarse": coarse_match(output, truth),
            "exact": exact_match(output, truth),
            "calls": result.calls,
            "output": output,
        }
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("n", type=int, nargs="?", default=20)
    parser.add_argument("--start-seed", type=int, default=0,
                        help="first fixture seed for a separate continuation shard")
    parser.add_argument("--primary", default="kilo")
    parser.add_argument("--fallback", default="groq")
    parser.add_argument("--output", type=Path, default=Path("docs/llm_exact_audit.jsonl"))
    args = parser.parse_args()
    if args.n < 1 or args.start_seed < 0:
        parser.error("n must be positive and --start-seed must be nonnegative")

    throttled = Event()
    rows = []
    with args.output.open("x") as receipt, ThreadPoolExecutor(max_workers=4) as executor:
        end_seed = args.start_seed + args.n
        for start in range(args.start_seed, end_seed, 4):
            seeds = range(start, min(start + 4, end_seed))
            batch = executor.map(
                lambda seed: run_pair(seed, args.primary, args.fallback, throttled), seeds
            )
            for row in batch:
                rows.append(row)
                receipt.write(json.dumps(row) + "\n")
                receipt.flush()
            if throttled.is_set():
                break

    completed = [
        row for row in rows
        if all(attempt.get("error") not in {"http_429", "benchmark_throttled"}
               for attempt in row["attempts"])
    ]
    for policy in (NAIVE, FULL):
        print(policy.name, {
            metric: sum(row[policy.name][metric] for row in completed)
            for metric in ("coarse", "exact", "calls")
        }, f"across {len(completed)} paired cases")
    fixture_matches = 0
    for row in completed:
        text, truth = make_receipt(row["seed"])
        fixture_matches += exact_match(read_fixture_layout(text), truth)
    print("fixture_layout", {"exact": fixture_matches, "calls": 0},
          f"across {len(completed)} paired cases")
    if throttled.is_set():
        print(f"Stopped after provider rate limit. "
              f"Receipt includes {len(rows) - len(completed)} interrupted pairs.")
        return 75
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
