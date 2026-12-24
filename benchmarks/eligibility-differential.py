"""Independent differential validation: python eligibility-differential.py BASE_TREE CANDIDATE_TREE."""
from copy import deepcopy
from datetime import date
import importlib.util, itertools, sys, random, json
from pathlib import Path

def load(path,name):
    spec=importlib.util.spec_from_file_location(name,Path(path)/"dalos"/"engine.py")
    m=importlib.util.module_from_spec(spec)
    sys.modules[name]=m
    spec.loader.exec_module(m)
    return m
a,b=[load(p,n) for p,n in zip(sys.argv[1:3],["base_engine","candidate_engine"])]
today=date(2026,1,1)
score_pass=dict(accuracy=2,reasoning=2,transfer=1)
score_fail=dict(accuracy=2,reasoning=2,transfer=0)
counts={"state_masks":0,"api_checks":0,"valid_states":0,"invalid_states":0,"assessment_checks":0}
def call(f,*args,**kwargs):
    try:
        result=f(*args,**kwargs)
        if hasattr(result,"order"): result=result.order
        return ("ok",result)
    except Exception as e:
        return (type(e).__name__,str(e))
def check(x,y,context):
    counts["api_checks"]+=1
    if x!=y: raise AssertionError((context,x,y))

# All 1024 edge subsets of a fixed five-node topological order; all Boolean mastery states;
# randomized input order exercises preservation of deterministic earliest-eligible order.
rng=random.Random(1472)
keys=list("abcde")
edges=list(itertools.combinations(keys,2))
for mask in range(1<<len(edges)):
    parents={k:[] for k in keys}
    for i,(p,c) in enumerate(edges):
        if mask>>i & 1: parents[c].append(p)
    nodes=[dict(id=k,title=k,objective=k,prerequisites=parents[k]) for k in keys]
    rng.shuffle(nodes)
    data=dict(domain="independent",concepts=nodes)
    ca,cb=a.Curriculum(data),b.Curriculum(data)
    assert ca.order==cb.order
    for bits in range(1<<len(keys)):
        state=a.new_session(ca,"Goal","beginner")
        for i,k in enumerate(keys):
            # Alternate explicit unpassed with absent; varied due date affects due order.
            if bits>>i & 1:
                state["progress"][k]={"passed":True,"review_stage":i%5,"due":"2026-01-01" if i%2 else "2026-01-02"}
            elif (mask+i)%2:
                state["progress"][k]={"passed":False,"review_stage":0,"due":None}
        counts["state_masks"]+=1
        for k in keys: check(call(a.available,state,ca,k),call(b.available,state,cb,k),("available",mask,bits,k))
        va=call(a.validate_session,state); vb=call(b.validate_session,state)
        check(va,vb,("session",mask,bits))
        check(call(a.next_concept,state),call(b.next_concept,state),("next",mask,bits))
        check(call(a.due_reviews,state,today),call(b.due_reviews,state,today),("due",mask,bits))
        if va[0]!="ok":
            counts["invalid_states"]+=1
            continue
        counts["valid_states"]+=1
        # Compare failed and successful updates including transitive revocation,
        # initial assessment of any valid eligible unmastered concept, not just next.
        for k in keys:
            if not a.available(state,ca,k): continue
            for score in (score_pass,score_fail):
                x,y=deepcopy(state),deepcopy(state)
                review=a.mastered(state,k)
                ra=call(a.assess,x,k,score,"Synthetic",today,review=review)
                rb=call(b.assess,y,k,score,"Synthetic",today,review=review)
                check((ra,x),(rb,y),("assess",mask,bits,k,score))
                counts["assessment_checks"]+=1
print(json.dumps(counts,indent=2))
