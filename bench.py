"""Benchmark: 200 seeded multi-step tasks x fault rates x 3 policies.
Tasks are a 6-step research-style pipeline over a synthetic corpus; the
'model' is a deterministic function (disclosed): this measures the
orchestration layer, not language-model quality. Success is judged by an
oracle comparing final output to ground truth (so silent corruption counts as failure)."""
import json, random, sys
from tripwire import FaultInjector, Runtime, Step
from tripwire.runtime import NAIVE, RETRY, FULL

def make_task(rng):
    docs = [rng.randint(1, 99) for _ in range(5)]
    truth = sum(sorted(docs)[-3:])
    def fetch(): return {"docs": docs}
    def top3(d): return {"top": sorted(d["docs"])[-3:]}
    def top3_slow(d): return {"top": sorted(d["docs"])[-3:]}   # independent fallback path
    def total(t): return {"sum": sum(t["top"])}
    def fmt(s): return {"answer": s["sum"]}
    steps = [
        Step("fetch", "search", fetch, check=lambda o: len(o.get("docs", [])) == 5),
        Step("rank", "llm", top3, ("fetch",), check=lambda o: len(o.get("top", [])) == 3, fallback=top3_slow),
        Step("sum", "calc", total, ("rank",), check=lambda o: "sum" in o),
        Step("fmt", "llm", fmt, ("sum",), check=lambda o: "answer" in o, fallback=fmt),
    ]
    return steps, truth

def run(rate, policy, n=200):
    ok = calls = 0
    for i in range(n):
        steps, truth = make_task(random.Random(i))
        rt = Runtime(policy, FaultInjector(rate, seed=i * 7 + 1))
        r = rt.run(steps)
        if r.ok and r.outputs["fmt"].get("answer") == truth: ok += 1
        calls += r.calls
    return {"success": ok / n, "calls_per_task": calls / n}

if __name__ == "__main__":
    res = {}
    for rate in (0.0, 0.1, 0.2, 0.3, 0.4):
        res[str(rate)] = {p.name: run(rate, p) for p in (NAIVE, RETRY, FULL)}
        print(rate, {k: (round(v["success"], 3), round(v["calls_per_task"], 2)) for k, v in res[str(rate)].items()})
    json.dump(res, open("docs/results.json", "w"), indent=1)
