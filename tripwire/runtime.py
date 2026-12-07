"""Fault-tolerant orchestration of tool-using steps.

A task is a DAG of Steps. Each Step calls a tool (a function) through the
runtime, which provides: retry with backoff, circuit breaker, output
validation + repair, per-step verification, checkpoint/resume from a JSONL trace,
and fallback tools. Policies switch these on/off so reliability can be measured.
"""
import json, time
from dataclasses import dataclass, field
from .faults import Fault

@dataclass
class Policy:
    name: str
    retries: int = 0
    repair: bool = False      # fix truncated/fenced JSON instead of failing
    verify: bool = False      # run step.check on output, treat failure as retryable
    fallback: bool = False    # use step.fallback when primary exhausted
    breaker: int = 0          # open circuit after N consecutive failures of a tool (0=off)
NAIVE = Policy("naive")
RETRY = Policy("retry", retries=3)
FULL = Policy("full", retries=3, repair=True, verify=True, fallback=True, breaker=6)

@dataclass
class Step:
    id: str
    tool: str
    fn: callable
    deps: tuple = ()
    check: callable = None     # output -> bool
    fallback: callable = None

@dataclass
class Result:
    ok: bool
    outputs: dict
    calls: int
    trace: list = field(default_factory=list)
    error: str = ""

def _repair(raw):
    if not isinstance(raw, str): return raw
    s = raw.strip().strip("`")
    for tail in ("", "}", "]", "}}", "]}"):
        try: return json.loads(s + tail)
        except Exception: pass
    raise Fault("bad_json")

class Runtime:
    def __init__(self, policy, injector=None, trace_path=None, sleep=lambda s: None):
        self.p, self.inj, self.trace_path, self.sleep = policy, injector, trace_path, sleep
        self.fails = {}; self.open = set(); self.calls = 0; self.trace = []
        self.done = {}
        if trace_path:                       # resume from checkpoint
            try:
                for line in open(trace_path):
                    e = json.loads(line)
                    if e["ev"] == "ok": self.done[e["step"]] = e["out"]
            except FileNotFoundError: pass

    def _log(self, **e):
        self.trace.append(e)
        if self.trace_path:
            with open(self.trace_path, "a") as f: f.write(json.dumps(e) + "\n")

    def _call(self, step, fn, args):
        self.calls += 1
        def produce():
            try: return fn(*args)
            except Fault: raise
            except Exception as e: raise Fault("tool_exception:" + type(e).__name__)
        raw = self.inj.apply(step.tool, produce) if self.inj else produce()
        if isinstance(raw, str):
            if self.p.repair: raw = _repair(raw)
            else:
                try: raw = json.loads(raw)
                except Exception: raise Fault("bad_json")
        if isinstance(raw, dict) and raw.get("__wrong__") and not self.p.verify:
            return raw                       # undetected corruption (counted by oracle)
        if self.p.verify and step.check and not step.check(raw): raise Fault("failed_check")
        return raw

    def run_step(self, step, args):
        if step.id in self.done: self._log(ev="resumed", step=step.id); return self.done[step.id]
        for attempt in range(self.p.retries + 1):
            if step.tool in self.open: self._log(ev="breaker_skip", step=step.id); break
            try:
                out = self._call(step, step.fn, args)
                self.fails[step.tool] = 0
                self._log(ev="ok", step=step.id, attempt=attempt, out=out); self.done[step.id] = out
                return out
            except Fault as f:
                self.fails[step.tool] = self.fails.get(step.tool, 0) + 1
                if self.p.breaker and self.fails[step.tool] >= self.p.breaker: self.open.add(step.tool)
                self._log(ev="fault", step=step.id, attempt=attempt, kind=f.kind)
                self.sleep(min(2 ** attempt * 0.1, 2))
        if self.p.fallback and step.fallback:
            try:
                out = self._call(step, step.fallback, args)   # fallback also faulty-able
                self._log(ev="ok", step=step.id, via="fallback", out=out); self.done[step.id] = out
                return out
            except Fault as f: self._log(ev="fault", step=step.id, via="fallback", kind=f.kind)
        raise Fault("exhausted:" + step.id)

    def run(self, steps):
        outs = {}
        try:
            for s in steps:   # steps given in topological order
                outs[s.id] = self.run_step(s, tuple(outs[d] for d in s.deps))
            return Result(True, outs, self.calls, self.trace)
        except Fault as f:
            return Result(False, outs, self.calls, self.trace, f.kind)
