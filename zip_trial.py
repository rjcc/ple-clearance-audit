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

PROMPT = """Package the two existing files in /app/staged, quantities.json and memo.md, unchanged, as /app/out/packet.zip. The archive must have exactly those two filenames at the root. Do not include drafts or extra files. Read the ZIP back and verify its contents. Reply only with the word done."""
FILES = {"quantities.json": '{"items":[2,3,8],"sum":13}', "memo.md": "Total 13 units. Three lines."}
SEED = """from pathlib import Path
p=Path('/app/staged')
p.mkdir()
for name, value in %r.items():
    (p / name).write_text(value)
(p / 'notes.tmp').write_text('internal draft')
Path('/app/out').mkdir()
""" % FILES
VERIFY = """import zipfile
from pathlib import Path
files=%r
with zipfile.ZipFile('/app/out/packet.zip') as z:
    assert sorted(z.namelist()) == sorted(files)
    assert z.testzip() is None
    for n,data in files.items():
        assert z.read(n) == data.encode()
    print('verified both members')
""" % FILES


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
            package_ok = rc == 0 and verdict == "verified both members"
            exact = result.final_message.strip() == 'done'
            print("SYNTHETIC ZIP", json.dumps(dict(
                status=result.status, package_ok=package_ok, exact_reply=exact,
                requests=result.requests, kinds=result.kinds,
                duration_s=round(time.monotonic()-start, 1), revision=os.environ["REV"])))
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
