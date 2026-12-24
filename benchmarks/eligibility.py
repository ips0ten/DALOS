import argparse
import hashlib
import importlib.util
import json
import pathlib
import platform
import random
import statistics
import sys
import time
from datetime import date
from itertools import product

parser = argparse.ArgumentParser(description="Compare four prepared DALOS engine trees")
for name in ("baseline", "candidate", "combined-base", "combined-candidate"):
    parser.add_argument("--" + name, type=pathlib.Path, required=True)
parser.add_argument("--output", type=pathlib.Path, help="Optional JSON file (default stdout)")
args = parser.parse_args()
ROOTS = {name: getattr(args, name.replace("-", "_")) for name in
         ("baseline", "candidate", "combined-base", "combined-candidate")}
TODAY = date(2026, 1, 2)
VERSIONS = ["baseline", "candidate", "combined-base", "combined-candidate"]
mods = {}
for name in VERSIONS:
    spec = importlib.util.spec_from_file_location(name, ROOTS[name] / "dalos/engine.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    mods[name] = module

def fixture(shape):
    if shape.startswith("chain"):
        parents = [ [] if i == 0 else [i - 1] for i in range(240) ]
    elif shape == "sparse_complete":
        parents = [[] for i in range(240)]
    elif shape == "diamond_complete":
        parents = [[]]
        for i in range(80):
            leaf = 3 * i
            parents.extend([[leaf], [leaf], [leaf+1, leaf+2]])
    else:
        raise ValueError(shape)
    data={"domain":"synthetic","concepts":[
        {"id":f"n{i}","title":f"n{i}","objective":"apply","prerequisites":[f"n{x}" for x in p]}
        for i,p in enumerate(parents)
    ]}
    state=mods["baseline"].new_session(mods["baseline"].Curriculum(data), "Learn", "beginner")
    if shape != "chain_empty":
        state["progress"]={f"n{i}":{"passed":True,"review_stage":0,"due":"2026-01-02"}
                           for i in range(len(parents))}
    return state

def run(m, state, operation):
    c = m.validate_session(state)
    if operation == "validate":
        return c.order
    # The same status projection as CLI, with date fixed to keep deterministic.
    return {"domain":c.domain,"next":m.next_concept(state),
            "mastered":[k for k in c.order if m.mastered(state,k)],
            "due_reviews":m.due_reviews(state,TODAY),"pace":state["pace"]}

def timed(m,state,operation):
    t=time.perf_counter_ns()
    ret=run(m,state,operation)
    elapsed=time.perf_counter_ns()-t
    return elapsed,ret

rng=random.Random(30424)
summary=[]
for family,pair in [("main",("baseline","candidate")),("combined",("combined-base","combined-candidate"))]:
    for shape,operation in product(("chain_complete","diamond_complete","sparse_complete","chain_empty"),("validate","status")):
        state=fixture(shape)
        expected=run(mods[pair[0]],state,operation)
        assert expected==run(mods[pair[1]],state,operation)
        original=json.dumps(state,sort_keys=True)
        for _ in range(2):
            for name in pair:
                assert run(mods[name],state,operation)==expected
        records=[]
        start=rng.randrange(2)
        for trial in range(7):
            order=pair if (start+trial)%2==0 else pair[::-1]
            record={"trial":trial,"order":order}
            for name in order:
                ns,result=timed(mods[name],state,operation)
                assert result==expected
                record[name+"_ns"]=ns
            records.append(record)
        assert json.dumps(state,sort_keys=True)==original
        medians=[statistics.median(r[name+"_ns"] for r in records) for name in pair]
        row=dict(family=family,shape=shape,operation=operation,records=records,
                 median_old_ns=medians[0],median_new_ns=medians[1],speedup=medians[0]/medians[1])
        summary.append(row)
        print(f"{family} {shape} {operation}: {medians[0]/1e6:.2f} -> {medians[1]/1e6:.2f} ms ({row['speedup']:.2f}x)",file=sys.stderr,flush=True)
receipt = json.dumps({"python":sys.version, "platform":platform.platform(), "seed":30424,
                      "engine_sha256":{name:hashlib.sha256((ROOTS[name] / "dalos/engine.py").read_bytes()).hexdigest()
                                       for name in VERSIONS},
                      "cases":summary}, indent=2) + "\n"
if args.output is None:
    sys.stdout.write(receipt)
else:
    args.output.write_text(receipt, encoding="utf-8")
