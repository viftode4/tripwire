import json, os, tempfile
from copy import deepcopy
from llm_bench import coarse_match, consistent, exact_match, make_receipt, read_fixture_layout
from receipt_workflow import parse_run, run_receipt
from tripwire import Runtime, Step, FaultInjector
from tripwire.runtime import FULL, NAIVE
def steps(): return [Step("a","t",lambda:{"x":1},check=lambda o:"x" in o), Step("b","t",lambda a:{"y":a["x"]+1},("a",),check=lambda o:"y" in o)]
def test_clean():
    r=Runtime(NAIVE).run(steps()); assert r.ok and r.outputs["b"]=={"y":2}
def test_resume():
    p=tempfile.mktemp(); Runtime(FULL,trace_path=p).run(steps())
    rt=Runtime(FULL,trace_path=p); r=rt.run(steps()); assert r.ok and rt.calls==0
def test_full_survives_faults():
    ok=sum(Runtime(FULL,FaultInjector(0.3,seed=i)).run(steps()).ok for i in range(100)); assert ok>=95
def test_exception_is_fault():
    r=Runtime(NAIVE).run([Step("a","t",lambda:1/0)]); assert not r.ok

def test_receipt_score_rejects_consistent_wrong_fields():
    for seed in range(48):
        text, truth = make_receipt(seed)
        output = read_fixture_layout(text)
        assert exact_match(output, truth)

        renamed = deepcopy(output)
        renamed["items"][0]["name"] = "Not printed on the receipt"
        assert consistent(renamed) and coarse_match(renamed, truth)
        assert not exact_match(renamed, truth)

        shifted_tax = deepcopy(output)
        shifted_tax["tax"] = round(output["tax"] + 0.01, 2)
        assert consistent(shifted_tax) and coarse_match(shifted_tax, truth)
        assert not exact_match(shifted_tax, truth)

        reordered = deepcopy(output)
        reordered["items"].reverse()
        assert exact_match(reordered, truth)

def test_receipt_workflow_requests_digit_after_fallback():
    pending = run_receipt('offline', 'rounding', 'manual', {})
    assert pending['ok']
    assert pending['review'] == {'status': 'review_required', 'row': 0}
    assert [event['kind'] for event in pending['trace'] if event['ev'] == 'fault'] == ['timeout'] * 4
    fallback = pending['trace'][4]
    assert fallback['step'] == 'read_evidence' and fallback['via'] == 'fallback'

    result = run_receipt('offline', 'rounding', 'manual', {'0': 5})
    assert result['ok']
    assert result['review']['prices'] == [25455, 40909, 909]
    assert result['review']['digit_reads'] == 1
    assert [event['step'] for event in result['trace'] if event['step'].startswith('read_line_')] == [
        'read_line_1',
    ]

def test_custom_receipt_uses_its_own_evidence_and_manual_reads():
    request = {
        'fault': 'invalid', 'mode': 'manual', 'policy': 'rounding',
        'receipt': '2 1201 ?401\n2 1701 ?401\nsubtotal 5802',
    }
    rounded = parse_run(request)
    assert rounded['ok']
    assert rounded['review'] == {'status': 'released', 'prices': [2401, 3401], 'digit_reads': 0}
    assert any(event['ev'] == 'fault' for event in rounded['trace'])

    request['policy'] = 'exact'
    assert parse_run(request)['review'] == {'status': 'review_required', 'row': 0}
    request['answers'] = {'0': 0}
    try:
        parse_run(request)
    except ValueError as error:
        assert 'valid thousands digit' in str(error)
    else:
        raise AssertionError('Accepted a leading zero')
    request['answers'] = {'0': 2}
    assert parse_run(request)['review'] == {'status': 'review_required', 'row': 1}
    request['answers']['1'] = 3
    assert parse_run(request)['review'] == {'status': 'released', 'prices': [2401, 3401], 'digit_reads': 2}

def test_two_failure_budget_requests_digit_when_wrong_evidence_agrees():
    request = {
        'fault': 'none', 'mode': 'manual', 'policy': 'rounding',
        'receipt': '1 10000 1?000\nsubtotal 10000',
    }
    assert parse_run(request)['review'] == {'status': 'released', 'prices': [10000], 'digit_reads': 0}
    request['failure_budget'] = 2
    assert parse_run(request)['review'] == {'status': 'review_required', 'row': 0}
    request['answers'] = {'0': 1}
    assert parse_run(request)['review'] == {'status': 'released', 'prices': [11000], 'digit_reads': 1}


if __name__=="__main__":
    for k,v in list(globals().items()):
        if k.startswith("test_"): v(); print("ok",k)
