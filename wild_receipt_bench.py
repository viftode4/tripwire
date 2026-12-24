"""Tripwire on real receipts: WildReceipt (jinhybr/WildReceipt, OpenMMLab tar), same fault model as bench.py.

Task per receipt: report the printed total (in cents) from the annotated text.
Pipeline (4 steps, like bench.py): fetch -> total (arithmetic check) -> fmt.
Truth: the Total_value label, only for receipts whose labels reconcile
(sum of Prod_price_value == Subtotal_value, and Subtotal + Tax + Tips == Total).
Faults: same FaultInjector as bench.py (rate, seed = i*7+1, 5 kinds).
Scope: the receipts are real; the faults are still injected, not produced by an OCR or LLM model.

Usage: python3 wild_receipt_bench.py DATA_DIR OUT_JSON [N]
"""
import json, random, re, sys
from pathlib import Path
from tripwire import FaultInjector, Runtime, Step
from tripwire.runtime import NAIVE, RETRY, FULL

LABEL = {"prod_price": 15, "subtotal": 17, "tax": 19, "tips": 21, "total": 23}

def cents(text):
    s = text.replace("$", "").replace(" ", "")
    if "." in s and "," in s:
        s = s.replace(",", "")
    s = s.replace(",", ".")
    m = re.fullmatch(r"(-?)(\d+)\.(\d\d)", s)
    if not m: return None
    v = int(m.group(2)) * 100 + int(m.group(3))
    return -v if m.group(1) else v

def load(data_dir):
    out, skipped = [], {"no_total": 0, "not_reconciled": 0}
    for name in ("train.txt", "test.txt"):
        for line in open(Path(data_dir) / name, encoding="utf-8"):
            rec = json.loads(line)
            by = {}
            for a in rec["annotations"]:
                by.setdefault(a["label"], []).append(a["text"])
            def vals(key):
                return [cents(t) for t in by.get(LABEL[key], [])]
            totals = [v for v in vals("total") if v is not None]
            subs = [v for v in vals("subtotal") if v is not None]
            if len(totals) != 1 or len(subs) != 1:
                skipped["no_total"] += 1; continue
            prices = [v for v in vals("prod_price") if v is not None]
            tax = sum(v for v in vals("tax") if v is not None)
            tips = sum(v for v in vals("tips") if v is not None)
            total, sub = totals[0], subs[0]
            if not prices or sum(prices) != sub or sub + tax + tips != total:
                skipped["not_reconciled"] += 1; continue
            out.append({"file": rec["file_name"], "prices": prices, "subtotal": sub,
                        "tax": tax + tips, "truth": total})
    return out, skipped

def make_task(r):
    def fetch():
        return {"prices": r["prices"], "subtotal": r["subtotal"], "tax": r["tax"]}
    def fetch_alt():   # independent path: same labels, reread from prices
        return {"prices": list(r["prices"]), "subtotal": sum(r["prices"]), "tax": r["tax"]}
    def total(f):
        return {"total": f["subtotal"] + f["tax"], "sum_ok": sum(f["prices"]) == f["subtotal"]}
    def fmt(t):
        return {"answer": t["total"]}
    steps = [
        Step("fetch", "search", fetch,
             check=lambda o: isinstance(o.get("prices"), list) and len(o["prices"]) > 0
                             and isinstance(o.get("subtotal"), int) and isinstance(o.get("tax"), int),
             fallback=fetch_alt),
        Step("total", "calc", total, ("fetch",),
             check=lambda o: o.get("sum_ok") is True and "total" in o),
        Step("fmt", "llm", fmt, ("total",), check=lambda o: "answer" in o, fallback=fmt),
    ]
    return steps, r["truth"]

def run(rows, rate, policy):
    ok = calls = 0
    for i, r in enumerate(rows):
        steps, truth = make_task(r)
        rt = Runtime(policy, FaultInjector(rate, seed=i * 7 + 1))
        res = rt.run(steps)
        if res.ok and res.outputs["fmt"].get("answer") == truth: ok += 1
        calls += res.calls
    return {"success": ok / len(rows), "calls_per_task": calls / len(rows)}

if __name__ == "__main__":
    # defaults let kaggle-run execute the script as-is, with receipts/ beside it
    data_dir = sys.argv[1] if len(sys.argv) > 1 else "receipts"
    out_path = sys.argv[2] if len(sys.argv) > 2 else "wild_receipt_result.json"
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 200
    rows, skipped = load(data_dir)
    # same seeds and first-n rule as bench.py: a fixed sample of the reconciled receipts
    rng = random.Random(0)
    sample = rows if len(rows) <= n else rng.sample(rows, n)
    res = {"receipts_reconciled": len(rows), "skipped": skipped, "n": len(sample), "rates": {}}
    for rate in (0.0, 0.1, 0.2, 0.3, 0.4):
        res["rates"][str(rate)] = {p.name: run(sample, rate, p) for p in (NAIVE, RETRY, FULL)}
        print(rate, {k: (round(v["success"], 3), round(v["calls_per_task"], 2))
                     for k, v in res["rates"][str(rate)].items()}, flush=True)
    print("reconciled", len(rows), "skipped", skipped, "n", len(sample))
    json.dump(res, open(out_path, "w"), indent=1)
