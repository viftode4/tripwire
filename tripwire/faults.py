"""Seeded fault injection for tool and model calls."""
import random, json
class Fault(Exception):
    def __init__(self, kind): super().__init__(kind); self.kind = kind
class FaultInjector:
    KINDS = ("rate_limit", "timeout", "bad_json", "tool_error", "wrong_answer")
    def __init__(self, rate=0.0, seed=0, kinds=None):
        self.rate, self.rng, self.kinds = rate, random.Random(seed), kinds or self.KINDS
        self.log = []
    def maybe(self, where):
        """Return a fault kind to apply at `where`, or None."""
        if self.rng.random() < self.rate:
            k = self.rng.choice(self.kinds); self.log.append((where, k)); return k
        return None
    def apply(self, where, produce):
        k = self.maybe(where)
        if k in ("rate_limit", "timeout", "tool_error"): raise Fault(k)
        out = produce()
        if k == "bad_json": return "```" + json.dumps(out)[:-1]  # truncated, fenced
        if k == "wrong_answer": return {"__wrong__": True}
        return out
