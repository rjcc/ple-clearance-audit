"""Offline verification. Use Python 3 and Node.js, with sum-products.mjs beside this file."""
import ast
import csv
import json
import subprocess
from collections import Counter
from pathlib import Path

root = Path(__file__).resolve().parent
book = json.loads((root / "completion.ipynb").read_text(encoding="utf8"))
source = ["".join(c["source"]) for c in book["cells"] if c["cell_type"]=="code"]
for code in source:
    ast.parse(code)
# Only the arithmetic fixtures in this notebook are needed. No SDK or inference.
fixtures = source[0].replace("import kaggle_benchmarks as kbench","")
assert "kbench." not in fixtures
scope = {}
exec(fixtures,scope)
exec(source[4].split("@kbench.task",1)[0],scope)
exec(source[5].split("for item in 'IJKL'",1)[0],scope)
packages = scope["packages"]
totals = {k:scope["oracle"](m,p) for k,(m,p) in packages.items()}
assert set(totals)==set("ABCDEFGHIJKL")
runner = """
import {sum_products_receipt} from './sum-products.mjs';
import fs from 'node:fs';
const inputs = JSON.parse(fs.readFileSync(0,'utf8'));
console.log(JSON.stringify(inputs.map(args=>sum_products_receipt(...args))));
"""
args = [[json.dumps(p),m] for m,p in packages.values()]
out = subprocess.run(["node","--input-type=module","-e",runner],cwd=root,input=json.dumps(args),text=True,check=True,capture_output=True)
observed = json.loads(out.stdout)
assert observed == [scope["product_receipt"](*a) for a in args]
assert [json.loads(o)["total"] for o in observed]==list(totals.values())
with (root/"replies.csv").open(encoding="utf8",newline="") as f:
    records = list(csv.DictReader(f))
assert len(records)==28
counts = Counter()
for i,row in enumerate(records,1):
    assert int(row["order"])==i
    assert row["amount"]==totals[row["case"]]
    assert all(row[k]=="1" for k in ("lookups","saves","readbacks"))
    exact = row["reply_required"]==row["reply_or_category"]
    assert int(row["all_pass"])==int(exact)
    if exact:
        assert len(row["reply_required"])==int(row["characters"])
    counts[row["condition"]] += int(exact)
detail = [r for r in records if r["condition"]=="detail"]
assert Counter(r["case"] for r in detail)==Counter(totals.keys())
assert all(r["calculator_calls"]=="1" and r["reply_required"]=="done" for r in detail)
print("12 exact calculator outputs verified. All 28 saved amounts and reported pass counts agree.",counts)
