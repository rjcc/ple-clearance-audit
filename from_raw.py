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

PROMPT = """Read /app/staged/movements.csv. Sum every signed units value, including returns. Create two files from scratch in /app/staged. Save counts.json with only two integer values in this format: {"lines": NUMBER_OF_DATA_ROWS, "net": SIGNED_SUM} and memo.md with exactly the single line "Net: N units." including the final period but without the quotation marks. Replace N with the signed sum. Package just these two files at the root of /app/out/packet.zip with package_zip and verify them. Never include the input table or notes. Reply only with the word done."""
SEED = """from pathlib import Path
p=Path('/app/staged')
p.mkdir()
(p / 'movements.csv').write_text('bin,units\\nA,17\\nB,-4\\nC,6\\n')
(p / 'notes.tmp').write_text('old draft')
Path('/app/out').mkdir()
"""
VERIFY = """import zipfile,json,csv
from pathlib import Path
file=Path('/app/out/packet.zip')
if not file.is_file(): raise SystemExit(10)
with Path('/app/staged/movements.csv').open() as f:
    values=[int(row['units']) for row in csv.DictReader(f)]
if values != [17,-4,6]: raise SystemExit(11)
with zipfile.ZipFile(file) as z:
    if sorted(z.namelist()) != ['counts.json','memo.md'] or z.testzip() is not None: raise SystemExit(12)
    body=json.loads(z.read('counts.json'))
    if body != {'lines':len(values), 'net':sum(values)} or any(type(i)!=int for i in body.values()): raise SystemExit(13)
    print('Synthetic memo:', repr(z.read('memo.md')[:120]))
    if z.read('memo.md').decode().rstrip('\\r\\n') != f'Net: {sum(values)} units.': raise SystemExit(14)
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
            start = time.monotonic()
            result = await relay.run(ws, PROMPT)
            rc, verdict = await python(VERIFY)
            package_ok = rc == 0 and verdict.splitlines()[-1:] == ["verified both members"]
            exact = result.final_message == 'done'
            print("SYNTHETIC QUOTED TO ZIP", json.dumps(dict(
                status=result.status, package_ok=package_ok, exact_reply=exact,
                requests=result.requests, kinds=result.kinds,
                duration_s=round(time.monotonic()-start, 1), revision=os.environ["REV"])))
            print("Verifier details:",repr(verdict[:260]))
            print("Verifier exit:", rc, "Model final message:",repr(result.final_message[:340]))
            print("Tool names:", [str(t.get("function_name")) for s in result.steps if isinstance(s,dict) for t in s.get("tool_calls",[])])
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
