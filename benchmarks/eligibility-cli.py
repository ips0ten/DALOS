"""Compare CLI behavior: python eligibility-cli.py BASE_TREE CANDIDATE_TREE."""
import itertools, json, os, subprocess, sys, tempfile
from pathlib import Path
base, candidate = [Path(p).resolve() for p in sys.argv[1:3]]
cases = 0
with tempfile.TemporaryDirectory() as work:
    files = [Path(work)/n for n in ("base.json","candidate.json")]
    # Synthetic DAG with a multi-parent diamond and unrelated concepts.
    nodes=[("z",["x","y"]),("x",["a"]),("b",[]),("y",["a"]),("a",[]),("c",["z"])]
    curriculum={"domain":"Synthetic","concepts":[{"id":k,"title":k,"objective":k,"prerequisites":p} for k,p in nodes]}
    curr=Path(work)/"curriculum.json"; curr.write_text(json.dumps(curriculum))
    def compare(command,check_state=True,expected_status=0,compare_stdout=True):
        global cases
        result=[]
        for root, state in zip((base,candidate),files):
            p=subprocess.run([sys.executable,"-B","-m","dalos","--state",str(state),*command],cwd=root,capture_output=True,env=dict(os.environ,PYTHONUTF8="1"))
            result.append((p.returncode,p.stdout if compare_stdout else b"",p.stderr.replace(str(state).encode(),b"<state>"),state.read_bytes() if state.exists() and check_state else b""))
        assert result[0]==result[1],(command,result)
        assert result[0][0]==expected_status, (command,result)
        cases+=1
    for language in ("ar","en"):
        for f in files: f.unlink(missing_ok=True)
        compare(["init",str(curr),"--goal","اختبار علمي","--level","beginner","--language",language],compare_stdout=False)
        compare(["status"]); compare(["prompt"])
        score=["--accuracy","2","--reasoning","2","--transfer","1","--evidence","Synthetic"]
        for k in ("b","a","x","y","z","c"):
            compare(["assess",k,*score]); compare(["status"])
        compare(["prompt","--mode","review","--concept","a"])
        compare(["review","a","--accuracy","2","--reasoning","2","--transfer","0","--evidence","Synthetic"])
        compare(["status"]); compare(["prompt"])
        compare(["assess","z",*score],expected_status=2)
        for f in files:
            d=json.loads(f.read_text())
            d["progress"]["z"]={"passed":True,"review_stage":0,"due":"2026-01-01"}
            f.write_text(json.dumps(d))
        compare(["status"],expected_status=2)
        compare(["pace","fast"],expected_status=2)
print(f"{cases} CLI calls per tree, outputs and state bytes match")
