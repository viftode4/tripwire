"""Tripwire bench on shifted seeds. Same code as tripwire/bench.py; only the seed base moves.
Usage: python3 heldout_seeds.py OFFSET [N]   (run from the repo root; prints success per policy)"""
import sys, random
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench
from tripwire import FaultInjector, Runtime
from tripwire.runtime import NAIVE, RETRY, FULL
OFF = int(sys.argv[1]); N = int(sys.argv[2]) if len(sys.argv) > 2 else 200
def run(rate, policy):
    ok = calls = 0
    for i in range(OFF, OFF + N):
        steps, truth = bench.make_task(random.Random(i))
        r = Runtime(policy, FaultInjector(rate, seed=i * 7 + 1)).run(steps)
        if r.ok and r.outputs["fmt"].get("answer") == truth: ok += 1
        calls += r.calls
    return round(ok / N, 3)
for rate in (0.2, 0.4):
    print("fault", rate, {p.name: run(rate, p) for p in (NAIVE, RETRY, FULL)})
