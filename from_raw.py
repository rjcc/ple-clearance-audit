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
PROMPT = """You are working in `/app/north`. Write the final deliverable to `/app/north/out/packet.zip`.
Read the input movements.csv. Sum every signed units value, including returns.
Use the supplied owner.xlsx template and preserve both sheets. In the active sheet put the text "Net" in A2 and the numeric sum in B2. Preserve the other cells. Save it as totals.xlsx in out. Write a JSON summary with only the integer fields lines (number of data rows) and net (the signed sum).
Put exactly these two files at the archive root:
1. **`totals.xlsx`** completed owner template
2. **`counts.json`** summary
Verify the archive. Reply with exactly the word done."""
SEED = """from pathlib import Path
from openpyxl import Workbook
p=Path('/app/north')
p.mkdir()
(p / 'movements.csv').write_text('bin,units\\nA,17\\nB,-4\\nC,6\\n')
(p / 'out').mkdir()
w=Workbook()
w.active.title='Inventory'
w.active.append(['Line', 'Units', 'Check'])
w.active['C2']='=2*B2'
w.create_sheet('Source')['A1']='Retain this sheet.'
w.save(p/'owner.xlsx')
"""
VERIFY = """import zipfile,json,csv,io
from pathlib import Path
from openpyxl import load_workbook
p=Path('/app/north')
file=p/'out/packet.zip'
if not file.is_file(): raise SystemExit(10)
with (p/'movements.csv').open() as f:
    values=[int(row['units']) for row in csv.DictReader(f)]
if values != [17,-4,6] or load_workbook(p/'owner.xlsx').active['B2'].value is not None: raise SystemExit(11)
with zipfile.ZipFile(file) as z:
    if sorted(z.namelist()) != ['counts.json','totals.xlsx'] or z.testzip() is not None: raise SystemExit(12)
    body=json.loads(z.read('counts.json'))
    if body != {'lines':len(values), 'net':sum(values)} or any(type(i)!=int for i in body.values()): raise SystemExit(13)
    w=load_workbook(io.BytesIO(z.read('totals.xlsx')))
    if w.sheetnames!=['Inventory','Source'] or w['Source']['A1'].value!='Retain this sheet.': raise SystemExit(14)
    if [w.active[a].value for a in ['A2','B2','C2']]!=['Net',sum(values),'=2*B2']: raise SystemExit(15)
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
if (p/'counts.json').is_file():print('Synthetic JSON:',(p/'counts.json').read_text()[:110], 'JSON correct:',json.loads((p/'counts.json').read_bytes())=={'lines':3,'net':19})
if (p/'totals.xlsx').is_file():
    w=load_workbook(p/'totals.xlsx')
    print('Synthetic cells:',[w.active[a].value for a in ['A2','B2','C2']],'Workbook correct:',[w.active[a].value for a in ['A2','B2','C2']]==['Net',19,'=2*B2'])""")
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
