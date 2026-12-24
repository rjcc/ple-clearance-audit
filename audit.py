"""Offline analysis of the public Pi reference. Never runs task code."""
import ast
from collections import defaultdict
from decimal import Decimal as D, ROUND_CEILING
import json
from pathlib import Path
from statistics import mean
import sys

base = Path(sys.argv[1]) / "artifacts"
rows = json.loads((base/"manifest.json").read_bytes())["tasks"]
assert len(rows) == 29
scores = {k: v["reward"] for k,v in rows.items()}
empty = [k for k,v in rows.items() if not v["files"]]
partial = [r for r in scores.values() if 0 < r < 1]
print("Mean, zeros, partials, perfect:", mean(scores.values()), sum(x==0 for x in scores.values()), len(partial), sum(x==1 for x in scores.values()))
print("Fraction of lost reward from partials", sum(1-x for x in partial) / sum(1-x for x in scores.values()))
print("No captured files:", empty)
print("All sessions ended ok:", all(v["ended"] == "ok" for v in rows.values()))
groups = defaultdict(list)
counts = {}
for k in sorted(rows):
    steps = json.loads((base/k/"trajectory.json").read_bytes())["steps"]
    actions = [s for s in steps if s["source"] == "agent"]
    n = len(actions)
    counts[k] = sum(len(s.get("observation",{}).get("results",[])) for s in steps)
    groups["<60" if n<60 else "60-99" if n<100 else "100+"].append(scores[k])
    print(k,"reward",scores[k],"agent steps",n,"tool requests",sum(len(s.get("tool_calls",[])) for s in actions),"recorded results",counts[k])
for g,v in groups.items():
    print("Agent steps",g,"n",len(v),"mean",mean(v))
for trigger in [12,24,48,100]:
    print("Extra result after",trigger,sum(v>trigger for v in counts.values()),"of 29,",sum(counts[k]>trigger for k in empty),"of 2 fileless")
def literals(task):
    p, = (base/task/"files").rglob("solution.py")
    data = {}
    for node in ast.parse(p.read_bytes()).body:
        if not isinstance(node, ast.Assign): continue
        try: v = ast.literal_eval(node.value)
        except (ValueError, TypeError): continue
        for target in node.targets:
            if isinstance(target, ast.Name): data[target.id]=v
            if isinstance(target, ast.Tuple) and isinstance(v,tuple):
                data.update((t.id,z) for t,z in zip(target.elts,v) if isinstance(t,ast.Name))
    return data

# Source-level sensitivity test. Treat the modeled doors as closed obstacles
# under the reported interpretation of A-101. This is not an IFC validator.
a=literals("data-hall-mep-routing")
b=literals("data-hall-mep-routing-offset")
# Hall A builds each end door outside the end of its roof segment.
east=a["CROSS_AISLE_EAST"]
west=east-a["CROSS_AISLE_CLEAR"]
t=a["DOOR_T"]
for label,x0,x1,doors in [
    ("A",west,east,[(west,west+t),(east-t,east)]),
    ("B",b["CA_WEST"],b["CA_EAST"],b["DOORS_X"])]:
    left=max(r for l,r in doors if l==x0)
    right=min(l for l,r in doors if r==x1)
    print(label,"nominal aisle",x1-x0,"door faces",left,right,"clear",right-left)
    assert x1-x0==1200 and right-left==1080
print("Hypothetical overhead margin, mm",D("3024.6")-460-2600)
# Sensitivity of the estimate, using transcribed items in the agent's memo.
# These exclusions need a pay-item review, even though the arithmetic agrees.
for exclude in (False,True):
    for cents in (False,True):
        amount = D("1309439") - (2107+3614)*exclude + (D("22.02")*685-15084)*cents
        bond = ((amount+D("504191.75")+3075440+500000)/1000).to_integral_value(rounding=ROUND_CEILING)*1000
        print("Exclude two additions",exclude,"keep cents on 2.38",cents,"subtotal",amount,"bond",bond)
