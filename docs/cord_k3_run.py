"""Third-edit sweep (PREREG-k3.md): the 891 blind mutants plus one further substitution on any other supporting check."""
import hashlib, json, sys, time
from itertools import product
from pathlib import Path
from collections import Counter

REPO = Path('/home/vlad/slime/inhabitants/zyrelyx-hack/home/tripwire')
sys.path.insert(0, str(REPO))
from cord_two_fault import rejects, score, PLACE, mask, normalized, rounding_aware, supporting_checks, substitutions, TEST_SHA256, review  # noqa
from cord_review import items, whole_idr  # noqa

test = Path(sys.argv[1])
labels = json.loads(Path(sys.argv[2]).read_text())['labels']
data = test.read_bytes()
assert hashlib.sha256(data).hexdigest() == TEST_SHA256
want = {(r['receipt_line'], r['unit_edit'], r['subtotal_edit']): r['label'] for r in labels}
t0 = time.time()
out = []
for row, line in enumerate(data.decode().splitlines()):
    receipt = json.loads(line)['gt_parse']
    menu = items(receipt.get('menu'))
    prices = tuple(whole_idr(i.get('price')) for i in menu)
    if not prices or None in prices:
        continue
    checks = supporting_checks(receipt, menu)
    unit_edits, subtotal_edits = [], []
    for index, check in enumerate(checks):
        for field, _, rep in substitutions(check):
            if field == 'unitprice': unit_edits.append((index, rep))
            elif field == 'subtotal_price': subtotal_edits.append((index, rep))
    if not unit_edits or not subtotal_edits:
        continue
    fixed, lower = mask(prices, PLACE)
    domains = tuple((0, 0) if b is None else (b, 9) for b in lower)
    truth = tuple((p - b) // PLACE for p, b in zip(prices, fixed))
    for ui, (ui_idx, unit) in enumerate(unit_edits):
        for si, (si_idx, sub) in enumerate(subtotal_edits):
            if (row, ui, si) not in want:
                continue
            base = checks.copy()
            base[ui_idx], base[si_idx] = unit, sub
            for ti in range(len(checks)):
                if ti in (ui_idx, si_idx):
                    continue
                for field, _, third in substitutions(checks[ti]):
                    mutated = base.copy()
                    mutated[ti] = third
                    exact = normalized(mutated, fixed)
                    rounded = rounding_aware(mutated, fixed, domains)
                    res = {}
                    for name, targets, budget in (('exact_1', exact, 1), ('rounded_2', rounded, 2)):
                        p_out, reads = review(domains, targets, truth, budget)
                        res[name] = {'wrong_lines': sum(g != e for g, e in zip(p_out, truth)),
                                     'reads': reads,
                                     'rejected': sum(rejects(t, truth) for t in targets),
                                     'budget': budget}
                    out.append({'row': row, 'unit_edit': ui, 'subtotal_edit': si, 'third_check': ti,
                                'third_field': field, 'label': want[(row, ui, si)],
                                'full_reads': sum(lo != hi for lo, hi in domains), **res})
print(json.dumps({'mutants3': len(out), 'seconds': round(time.time() - t0, 1)}))
Path('per_case_k3.json').write_text(json.dumps(out))
