import json, os, tempfile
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
if __name__=="__main__":
    for k,v in list(globals().items()):
        if k.startswith("test_"): v(); print("ok",k)
