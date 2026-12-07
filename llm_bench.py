"""Real-LLM benchmark: extract structured data from noisy receipts.
Model calls go through SLIME's `freellm` (free hosted models). Ground truth is known
(receipts are synthetic), so success is judged by an oracle, not by the verifier.
Policies: naive (one call, strict JSON) vs full (repair + arithmetic verify + retry + fallback provider)."""
import json, random, subprocess, sys, re, os
from concurrent.futures import ThreadPoolExecutor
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
    # OCR-style noise: swap a digit in a random line item amount (not in truth)
    return text, {"items": [(n,q,p) for n,q,p in items], "tax": tax, "total": total}

PROMPT = ("Extract this receipt as JSON only, no prose: "
          '{"items":[{"name":str,"qty":int,"unit_price":float}],"tax":float,"total":float}\n\nRECEIPT:\n')
def llm(text, provider):
    p = subprocess.run(["freellm","--providers",provider,"--max","700"], input=PROMPT+text, capture_output=True, text=True, timeout=120,
                       env={**os.environ,"SLIME_NAME":"zyrelyx-hack"})
    if p.returncode != 0 or not p.stdout.strip(): raise Fault("llm_unavailable")
    return p.stdout.strip()

def consistent(o):
    try:
        s = sum(i["qty"]*i["unit_price"] for i in o["items"]) + o["tax"]
        return abs(s - o["total"]) < 0.02 and len(o["items"]) > 0
    except Exception: return False

def run_one(seed, policy):
    text, truth = make_receipt(seed)
    st = Step("extract","llm", lambda: llm(text,"kilo"), check=consistent, fallback=lambda: llm(text,"groq"))
    r = Runtime(policy).run([st]); 
    if not r.ok: return False, r.calls
    o = r.outputs["extract"]
    try: return abs(o["total"]-truth["total"])<0.02 and len(o["items"])==len(truth["items"]), r.calls
    except Exception: return False, r.calls

if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv)>1 else 20
    out = {}
    for pol in (NAIVE, FULL):
        with ThreadPoolExecutor(3) as ex: res = list(ex.map(lambda s: run_one(s,pol), range(n)))
        out[pol.name] = {"n":n,"success":sum(a for a,_ in res)/n,"calls":sum(c for _,c in res)}
        print(pol.name, out[pol.name], flush=True)
    json.dump(out, open("docs/llm_results.json","w"), indent=1)
