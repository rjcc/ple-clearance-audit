# What changed when Opus could call a calculator?

24 December 2026 · [Rerunnable notebook](hosted.ipynb) · [Experimental Pi code](https://github.com/rjcc/ple-clearance-audit/tree/f340fc022708f7c5d0a3eb9ede1e7043027afedd) · [Submitted starter](https://github.com/rjcc/ple-clearance-audit/tree/1d04b5c5b6c3aaee46f81683939be5dfc9a80082)

These are original synthetic examples. Kaggle Benchmarks served Claude Opus 5.5 and Gemini 4 Neon and executed Python callbacks. The tests used in-memory reports, with no PLE tasks, competition proxy, judge, or Pi process. The controls omit a calculator. Pi already has shell access. The comparison cannot estimate how much a new tool would help Pi or how either configuration would score on PLE.

## First check — would a wording change suffice?

I varied one instruction about when to copy a returned value. Each model saw two project registers with conflicting revisions. The outputs had to preserve a literal code, calculate a clear width, classify it at a threshold and find an approved voltage or report missing evidence. All eight runs called the lookup, filed the correct four strings, read the record back and replied exactly `done` after surrounding whitespace was stripped. The old and new prompts each passed 4/4. I kept the original wording in the experimental Pi branch.

- D returned `["00018-F","1704.1","PASS","MISSING"]`.
- E returned `["0031-A","1699.0","FAIL","440"]`.

A separate [sandbox wording check](SANDBOX.md) also tied. That page records a correction I made to one stock-cutting answer after seeing the model outputs.

## Second check — signed quantity estimates

The models received the same instructions in both conditions. Each looked up quantities and rates, included the credit, applied a multiplier and saved a two-place amount. I added a `sum_products` tool only in the second condition. The grader independently used rational arithmetic. A full pass required the exact amount, a lookup, one save, a readback in that order, and the one-word reply `done`. The grader ignored calculator calls when checking the sequence.

The first two estimates had six rows each. After reviewing A and B, I added two eight-row estimates for Opus and measured elapsed time. The notebook generated both before starting C and reversed the order of conditions on D. Each model saw each applicable condition once. The times include the Kaggle service and all tool turns. They are wall-clock observations from two pairs, with no correction for service load.

| Model | Estimate | Final amount in both runs | Without calculator | With calculator |
|---|---|---:|---|---|
| Claude Opus 5.5 | A | 102744.68 | Reply mismatch | Pass |
| Claude Opus 5.5 | B | 209365.16 | Reply mismatch | Pass |
| Claude Opus 5.5 | C | 1109544.00 | Reply mismatch, 34.74 s | Pass, 22.24 s |
| Claude Opus 5.5 | D | 1029606.07 | Two saves, 43.16 s | Reply mismatch, 8.69 s |
| Gemini 4 Neon | A | 102744.68 | Pass | Pass |
| Gemini 4 Neon | B | 209365.16 | Pass | Pass |

**All twelve final amounts were correct.** See the [observations in run order](estimates.csv), transcribed from the notebook output. Opus met every requirement on 0/4 unaided runs and 3/4 calculator runs. Gemini passed 2/2 in each condition. The calculator was called once in every enabled trial. In the two timed pairs Opus took a combined 77.90 s without it and 30.93 s with it. The observed gain concerns completion and time. These examples provide no evidence of increased numerical accuracy.

A reply mismatch means that the saved value and action sequence passed, leaving only the final string check. The estimate code did not log the final reply text. For Opus D without a calculator, two saves invalidated the sequence, so the final reply status cannot be inferred. That run still ended with the correct saved amount.

## Reproduce the comparison

Open [hosted.ipynb](hosted.ipynb) in a fresh Kaggle Benchmarks notebook. The six code cells preserve the order of the original runs. They use `anthropic/claude-opus-5-5@default` and `google/gemini-4-neon`. Check the AI quota before execution. The notebook makes 20 multi-turn trial requests in total. Model defaults and service latency can change. It requires no private dataset or account credentials in the code.

The Kaggle callback computes an exact decimal sum to the required precision using Python Decimal. The experimental Pi tool uses fixed-point integers. To check the latter against an independent rational reference without a model, run the following from a clone of the [project](https://github.com/rjcc/ple-clearance-audit) on a machine with Node and Python 3.

```sh
git fetch origin decimal-check live-tests
git worktree add --detach ../ple-decimal-tests f340fc022708f7c5d0a3eb9ede1e7043027afedd
git show origin/live-tests:crosscheck.py > ../ple-decimal-tests/crosscheck.py
git show origin/live-tests:test-sum-products.mjs > ../ple-decimal-tests/test-sum-products.mjs
cd ../ple-decimal-tests
node test-sum-products.mjs
python3 crosscheck.py
```

The nine calculator tests passed. The JavaScript tool matched the rational reference on all four estimates and 1,200 seeded, signed examples with 1–32 rows. This checks the arithmetic provided correct inputs. A model can still omit a line, transcribe a rate incorrectly or apply the wrong rounding rule.

## Separate Pi checks

The [local-mode jobs](https://github.com/rjcc/ple-clearance-audit/actions/runs/51682071131) use disposable copies of the experimental Pi branch with Qwen3-1.7B and Qwen3-4B. They check for regressions in startup, ordinary tool use and cancellation. The kit does not ask the agent to compute the estimates above. Inspect each stage in the logs. The [1.7B job](https://github.com/rjcc/ple-clearance-audit/actions/runs/51682071131/job/159759687571) passed build, model, listen, smoke, MCP and cancel. Its artifact warning and own-model status are expected for this check. No development artifacts were copied to the calculator branch. A valid replacement would require fresh matching artifacts and verification with the declared provider.
