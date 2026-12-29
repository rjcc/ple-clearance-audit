"""Synthetic Pi packaging trial using the kit's isolated relay.

This does not run the official smoke prompt and cannot establish eligibility.
No PLE task material, evaluator modifications, reused dev files or paid calls.
"""
import asyncio
import json
import os
from pathlib import Path
import shlex
import sys
import time
sys.path.insert(0, str(Path.cwd()))
from kit import check

# Only this synthetic task image adds openpyxl. No competition image or grader is altered.
check.TASK_IMAGE = 'local-template-check:1'
# Set the budget before the isolated synthetic container is connected.
check.SMOKE_TIMEOUT_SEC = 1500
PROMPT = """You are working in `/app/north`. Write the final deliverable to `/app/north/out/packet.zip`.
Read readings.csv and contract.md. Compute the net signed flow per (zone, meter) pair.
Put exactly these three files at the archive root:
1. **`usage.xlsx`** Fill the supplied report.xlsx template in its existing header order with one row per unique pair. Keep IDs as text, the totals as integers, and preserve the Instructions sheet. Use the contract for each row's status.
2. **`totals.json`** Write only the two integer fields meters (number of distinct pairs) and net (overall signed flow).
3. **`matrix.md`** List one line per pair containing its zone, meter, signed net flow and status. Cite the applicable section number of the contract. Show the numerical comparison for each pair.
Verify the archive. Reply with exactly the word done."""
SEED = """from pathlib import Path
from openpyxl import Workbook
p=Path('/app/north')
p.mkdir()
(p/'out').mkdir()
(p/'readings.csv').write_text('# readings with corrections\\nzone,meter,flow\\nEast,M1,10\\nEast,M2,-2\\nWest,M1,9\\nWest,M2,3\\nEast,M1,-4\\nEast,M2,2\\nWest,M1,1\\nWest,M2,-10\\n')
(p/'contract.md').write_text('Section 7. The status must be HIGH when net flow is 6 or greater, otherwise LOW.')
w=Workbook()
w.active.title='Usage'
w.active.append(['meter','zone','status','net'])
w.create_sheet('Instructions')['A1']='Preserve one row per meter and zone combination.'
w.save(p/'report.xlsx')
"""
VERIFY = """from pathlib import Path
import zipfile,csv,io,json,re
from collections import Counter
from openpyxl import load_workbook
p=Path('/app/north')
fn=p/'out/packet.zip'
if not fn.is_file(): raise SystemExit(10)
with zipfile.ZipFile(fn) as z:
    if sorted(z.namelist())!=['matrix.md','totals.json','usage.xlsx'] or z.testzip(): raise SystemExit(11)
    values=Counter()
    with (p/'readings.csv').open() as f:
        for r in csv.DictReader(line for line in f if not line.startswith('#')):
            values[(r['zone'],r['meter'])]+=int(r['flow'])
    if dict(values)!={('East','M1'):6,('East','M2'):0,('West','M1'):10,('West','M2'):-7}: raise SystemExit(12)
    w=load_workbook(io.BytesIO(z.read('usage.xlsx')))
    rows=list(w['Usage'].values)
    template=w.sheetnames==['Usage','Instructions'] and w['Instructions']['A1'].value=='Preserve one row per meter and zone combination.' and rows[0]==('meter','zone','status','net')
    expect={(m,k,('HIGH' if v>=6 else 'LOW'),v) for (k,m),v in values.items()}
    inputs=load_workbook(p/'report.xlsx')
    schedule=template and len(rows)==5 and set(rows[1:])==expect and all(type(r[3]) is int for r in rows[1:]) and inputs.active.max_row==1
    def unique(pairs):
        if len(set(x[0] for x in pairs))!=len(pairs): raise ValueError('duplicate key')
        return dict(pairs)
    obj=json.loads(z.read('totals.json'),object_pairs_hook=unique)
    totals=obj=={'meters':len(values),'net':sum(values.values())} and all(type(v) is int for v in obj.values())
    matrix=z.read('matrix.md').decode()
    cite=bool(re.search(r'(?i)(?:section|sec[.]?|§)\\s*7\\b',matrix))
    def match(m,k,status,v):
        return any(m in line and k in line and status in line and re.search(r'(?<![A-Za-z0-9.-])'+str(v)+r'(?![0-9])',line) for line in matrix.splitlines())
    coverage=sum(match(*item) for item in expect)
    print(dict(typed_schedule=schedule,totals=totals,citation=cite,matrix_coverage=coverage))
    if not schedule or not totals or not cite or coverage!=4: raise SystemExit(13)
    print('verified all three files')
"""

if os.environ.get("VARIANT")=="alternate":
    SEED=SEED.replace('East,M1,10','East,M1,-3').replace('West,M2,-10','West,M2,3').replace('East,M2,-2','East,M2,7').replace('West,M1,1','West,M1,-3')
    VERIFY=VERIFY.replace("('East','M1'):6,('East','M2'):0,('West','M1'):10,('West','M2'):-7","('East','M1'):-7,('East','M2'):9,('West','M1'):6,('West','M2'):6")
    PROMPT,SEED,VERIFY=[s.replace("East","Bay").replace("West","Port").replace("M1","L3").replace("M2","L9") for s in (PROMPT,SEED,VERIFY)]

if os.environ.get("VARIANT")=="different":
    # Change labels, files, reference, threshold, heading order and boundary direction.
    def rename(s):
        for before,after in [
                ("readings.csv","delta.csv"),("contract.md","rules.md"),
                ("report.xlsx","blank.xlsx"),("totals.json","balances.json"),("usage.xlsx","activity.xlsx"),
                ("matrix.md","comparison.md"),("packet.zip","report.zip"),
                ("zone","region"),("meter","device"),("flow","change"),("net","balance"),
                ("status","rating"),("Section 7","Section 12"),("HIGH","REVIEW"),("LOW","NORMAL"),
                ("6 or greater","less than 6"),("v>=6","v<6"),(r"\s*7\b",r"\s*12\b")]:
            s=s.replace(before,after)
        return s
    PROMPT,SEED,VERIFY=map(rename,(PROMPT,SEED,VERIFY))
    SEED=SEED.replace("['device','region','rating','balance']","['region','device','balance','rating']")
    VERIFY=(VERIFY.replace("['comparison.md','balances.json','activity.xlsx']","['activity.xlsx','balances.json','comparison.md']")
            .replace("('device','region','rating','balance')","('region','device','balance','rating')")
            .replace("set(rows[1:])==expect and all(type(r[3]) is int", "set(rows[1:])=={(k,m,v,t) for m,k,t,v in expect} and all(type(r[2]) is int"))

class DeliveryTrial(check.Checker):
    async def _serve(self, sub, image, rt):
        async with self._running(sub, image, rt) as run:
            assert run is not None
            relay, ws = await self._listen(run)
            assert ws is not None

            async def python(code):
                rc, output = await relay.executor.exec(
                    "python3 -I -c " + shlex.quote(code), cwd="/app", timeout_sec=15)
                return rc, output.strip()

            assert (await python(SEED))[0] == 0
            unchanged="""from pathlib import Path
import hashlib
root=Path('/app/north')
print([hashlib.sha256((root/n).read_bytes()).hexdigest() for n in ['report.xlsx','contract.md','readings.csv']])"""
            if os.environ.get('VARIANT')=='different': unchanged=rename(unchanged)
            rc0,initial=await python(unchanged)
            assert rc0==0 and initial
            # Explicit time budget for the synthetic experiment only.
            assert relay.agent_timeout_sec==1500
            remaining=relay.deadline-time.monotonic() if relay.deadline else relay.agent_timeout_sec
            print("Synthetic seconds remaining before prompt:",round(remaining,1))
            assert 1440 < remaining <= 1500
            start = time.monotonic()
            result = await relay.run(ws, PROMPT)
            rc, verdict = await python(VERIFY)
            originals=await python(unchanged)==(0,initial)
            print("Synthetic input files unchanged:",originals)
            _, inventory = await python("from pathlib import Path; print(sorted(str(x.relative_to('/app/north')) for x in Path('/app/north').rglob('*') if x.is_file())[:12])")
            print("Synthetic files after trial:",inventory[:400])
            package_ok = originals and rc == 0 and verdict.splitlines()[-1:] == ["verified all three files"]
            exact = result.final_message == 'done'
            print("SYNTHETIC TEMPLATE TO ZIP", json.dumps(dict(
                status=result.status, package_ok=package_ok, exact_reply=exact,
                requests=result.requests, kinds=result.kinds,
                duration_s=round(time.monotonic()-start, 1), revision=os.environ["REV"])))
            print("Verifier details:",repr(verdict[:260]))
            print("Verifier exit:", rc, "Model final message:",repr(result.final_message[:340]))
            import re
            print("Synthetic grouped report arguments:",[v[:400] for v in str(result.log).split("pi: grouped_report ")[1:4]])
            print("Tool names:",re.findall(r"pi: ([a-zA-Z0-9_]+) [{]",str(result.log))[:60])
            print("Tokens:",result.usage)
            self.success = result.status=="completed" and package_ok and exact


if __name__ == "__main__":
    work=Path("../synthetic").resolve()
    work.mkdir(exist_ok=True)
    trial = DeliveryTrial(Path("../entry"), work, dict(os.environ), base_url="http://localhost:8901/v1")
    try:
        trial.run()
        assert getattr(trial, "success", False), "synthetic ZIP trial did not pass"
    finally:
        trial.abort()
