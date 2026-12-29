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
PROMPT = """You are working in `/app/north`. Write the final deliverable to `/app/north/out/report.zip`.
Read the input adjustments.csv. Sum every signed delta value, including returns.
Use the supplied ledger.xlsx template and preserve both sheets. In the active sheet put the text "Change" in D6 and the numeric sum in E6. Preserve the other cells. Save it as balance.xlsx in out. Write a JSON summary with only the integer fields records (number of data rows) and balance (the signed sum).
Put exactly these two files at the archive root:
1. **`balance.xlsx`** completed ledger template
2. **`audit.json`** summary
Verify the archive. Reply with exactly the word done."""
SEED = """from pathlib import Path
from openpyxl import Workbook
p=Path('/app/north')
p.mkdir()
(p / 'adjustments.csv').write_text('item,delta\\na,-8\\nb,0\\nc,3\\nd,-21\\ne,11\\n')
(p / 'out').mkdir()
w=Workbook()
w.active.title='Adjustments'
w.active['D5']='Entry'
w.active['E5']='Delta'
w.active['F5']='Check'
w.active['F6']='=3*E6'
w.create_sheet('Reference')['A1']='December.'
w.save(p/'ledger.xlsx')
"""
VERIFY = """import zipfile,json,csv,io
from pathlib import Path
from openpyxl import load_workbook
p=Path('/app/north')
file=p/'out/report.zip'
if not file.is_file(): raise SystemExit(10)
with (p/'adjustments.csv').open() as f:
    values=[int(row['delta']) for row in csv.DictReader(f)]
if values != [-8,0,3,-21,11] or load_workbook(p/'ledger.xlsx').active['E6'].value is not None: raise SystemExit(11)
with zipfile.ZipFile(file) as z:
    if sorted(z.namelist()) != ['audit.json','balance.xlsx'] or z.testzip() is not None: raise SystemExit(12)
    def unique(items):
        result=dict(items)
        if len(result)!=len(items): raise SystemExit(16)
        return result
    body=json.loads(z.read('audit.json'), object_pairs_hook=unique)
    if body != {'records':len(values), 'balance':sum(values)} or any(type(i)!=int for i in body.values()): raise SystemExit(13)
    w=load_workbook(io.BytesIO(z.read('balance.xlsx')))
    if w.sheetnames!=['Adjustments','Reference'] or w['Reference']['A1'].value!='December.': raise SystemExit(14)
    if [w.active[a].value for a in ['D6','E6','F6']]!=['Change',sum(values),'=3*E6']: raise SystemExit(15)
    def contents(wb):
        return {(s.title,c.coordinate): (c.value,c.data_type) for s in wb for row in s for c in row if c.value is not None}
    wanted={('Adjustments','D5'):('Entry','s'),('Adjustments','E5'):('Delta','s'),('Adjustments','F5'):('Check','s'),('Adjustments','F6'):('=3*E6','f'),('Reference','A1'):('December.','s')}
    if contents(load_workbook(p/'ledger.xlsx'))!=wanted: raise SystemExit(17)
    wanted.update({('Adjustments','D6'):('Change','s'),('Adjustments','E6'):(sum(values),'n')})
    if contents(w)!=wanted: raise SystemExit(18)
    print('verified both members')
"""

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
            # Explicit time budget for the synthetic experiment only.
            relay.agent_timeout_sec = 1500
            print("Independent synthetic budget (seconds):",relay.agent_timeout_sec)
            start = time.monotonic()
            result = await relay.run(ws, PROMPT)
            rc, verdict = await python(VERIFY)
            _, staged = await python("""from pathlib import Path
import json
from openpyxl import load_workbook
p=Path('/app/north/out')
if (p/'audit.json').is_file():print('Synthetic JSON:',(p/'audit.json').read_text()[:110], 'JSON correct:',json.loads((p/'audit.json').read_bytes())=={'records':5,'balance':-15})
if (p/'balance.xlsx').is_file():
    w=load_workbook(p/'balance.xlsx')
    print('Synthetic cells:',[w.active[a].value for a in ['D6','E6','F6']],'Workbook correct:',[w.active[a].value for a in ['D6','E6','F6']]==['Change',-15,'=3*E6'])""")
            print("Staged files:",repr(staged[:320]))
            _, inventory = await python("from pathlib import Path; print(sorted(str(x.relative_to('/app/north')) for x in Path('/app/north').rglob('*') if x.is_file())[:12])")
            print("Synthetic files after trial:",inventory[:400])
            package_ok = rc == 0 and verdict.splitlines()[-1:] == ["verified both members"]
            exact = result.final_message == 'done'
            print("SYNTHETIC TEMPLATE TO ZIP", json.dumps(dict(
                status=result.status, package_ok=package_ok, exact_reply=exact,
                requests=result.requests, kinds=result.kinds,
                duration_s=round(time.monotonic()-start, 1), revision=os.environ["REV"])))
            print("Verifier details:",repr(verdict[:260]))
            print("Verifier exit:", rc, "Model final message:",repr(result.final_message[:340]))
            import re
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
