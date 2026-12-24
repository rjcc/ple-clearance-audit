# SPDX-License-Identifier: Apache-2.0
"""Independent synthetic tasks only. No dev data, official checks or scores."""
import os
from pathlib import Path
import re
import sys
from unittest.mock import patch

from kit import check

# Reuse the pinned Apache-2.0 PLE loopback stub and docker/relay transport.
# The tool serves an invented schedule, entirely unrelated to the dev dataset.
schedule = "Upstream equipment. Motor R-17: 240 V. Motor R-71: 415 V. Motor R-19: 230 V."
stub = check.MCP_STUB.replace("secret_word", "motor_schedule").replace(
    "Returns the secret word.", "Returns the motor register with rated voltages."
).replace('"text": WORD', '"text": ' + repr(schedule))
stub = stub.replace('        results["tools/call"] =', '        print("REGISTER_READ", flush=True)\n        results["tools/call"] =')
assert "REGISTER_READ" in stub and schedule in stub
compile(stub, "fixture", "exec")

cases = [
    ("clearance", False,
     "A service opening is 1570 mm wide before lining. A liner 35 mm thick "
     "is installed on each side. What clear width remains in millimetres? "
     "Write the integer alone, without units, to /app/width.txt. "
     "When the file exists, reply with just done.",
     "width.txt", str(1570-2*35)),
    ("voltage", True,
     "Use the motor register from the MCP tool `motor_schedule` on server `apps` "
     "to find the rated voltage of motor R-71. Write the integer alone, in volts "
     "without units, to /app/rating.txt. When the file exists, reply with just done.",
     "rating.txt", "415")
]

class Lab(check.Checker):
    async def _serve(self, sub, image, rt):
        for label, use_tool, prompt, path, expected in cases:
            async with self._running(sub, image, rt, suffix="-lab-"+label) as run:
                if run is None:
                    raise RuntimeError("No synthetic task container")
                rl, ws = await run.connect(label, mcp=use_tool)
                if ws is None:
                    raise RuntimeError("No synthetic task connection")
                trial = await rl.run(ws, prompt)
                if trial.infra:
                    raise RuntimeError("Synthetic test infrastructure error")
                code, value, _ = await rl.executor.exec("cat /app/" + path, cwd="/app", timeout_sec=15)
                exact = code == 0 and value.strip() == expected
                tools = re.findall(r"pi: ([a-zA-Z0-9_]+) [{]", str(trial.log))
                reply = trial.final_message.strip() == "done"
                looked_up = use_tool and "REGISTER_READ" in check.stack.docker("logs", run.task, timeout=15).stdout.splitlines()
                passed = exact and reply and trial.status == "completed" and (not use_tool or looked_up)
                print("LAB", label, "pass" if passed else "miss",
                      "status", trial.status, "file", exact, "reply", reply,
                      "server_lookup", looked_up, "actions", tools[:15], "requests", trial.requests,
                      "tokens", trial.usage, flush=True)
                self.report.add("lab-"+label, "pass" if passed else "warn", "Synthetic exercise only")

print("CUSTOM LAB ONLY | Neither a PLE readiness check nor a score",flush=True)
runner = Lab(Path("../entry").resolve(), Path("../lab").resolve(), dict(os.environ),
             base_url="http://localhost:8901/v1")
runner.work.mkdir(parents=True, exist_ok=True)
with patch.object(check, "MCP_STUB", stub):
    try:
        report = runner.run()
        sys.exit(0 if report.ok else 1)
    finally:
        runner.abort()