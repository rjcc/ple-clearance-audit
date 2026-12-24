# Engineering checks for Pi

Experimental overlay for the Apache-2.0 [official starter](https://github.com/physical-engineerings-last-exam/submission-template). The original harness.py blob is `44b2fe39a3846bfcb7414391a7f99fc7196a872e`. It changes the harness and needs a fresh run over the 29 tasks before it can replace a submitted commit.

The experiment gives Pi a small Python helper on the task side. The harness stages it once through the standard file relay, with a five-second timeout. It skips staging with under five minutes left. There is no new model session, dependency or network service. The prompt asks Pi to check the actual files, correct verified defects and recheck once. Pi decides whether to invoke the tool. Each invocation accepts up to 64 KiB of JSON, 32 checks per category and returns at most eight issues. The agent still spends tokens on the prompt and tool calls.

## Controlled test

Run `python -B -m unittest -v test_verify` in the directory containing the three Python files. The tests use temporary fixtures and a mock file relay. No Docker, keys or benchmark data are needed.

| Cumulative checks | Seeded faults detected out of 16 |
| --- | ---: |
| File exists and contains bytes | 2 |
| Plus format checks | 6 |
| Plus literal source quotes, conversions and box clearances | 15 |
| Plus a required asset tag on the same line as the quote | 16 |

Each fixture injects one error. Six concern missing, empty or damaged deliverables, three involve source evidence, four involve units and three involve geometry. Ten valid checks also passed in one control request. The cases were constructed to exercise these checks. They do not estimate benchmark accuracy.

The useful failure was a real quote from the wrong row. A synthetic schedule lists Panel A at 480 V and Panel B at 208 V. Searching for 208 V alone succeeded. Requiring Panel A on the same line caught the swap. A separate negative control deliberately passes a wrong report when the agent supplies both the wrong voltage and the wrong asset tag. Derive expected tags from the request independently of the report.

The helper screens file structure, not document semantics. Office files get a package check. PDF and IFC files get boundary checks. Quotes require a UTF-8 extract. Boxes must use common coordinates and units. A flagged envelope can enclose empty space, so inspect actual solids before acting.

## Promotion criteria

Use this branch without reusing the starter's artifact directory. Run the official kit check, generate all 29 dev outputs with eval/run.py, commit the regenerated artifacts and verify them with the kit. Compare matched tasks against the same model and judge with the original prompt. Report score, time, calls and token use, including tool skips and false alarms. No live dev result is claimed here.
