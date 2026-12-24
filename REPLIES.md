# A correct amount and a failed handoff

December 24, 2026 · [Notebook](completion.ipynb) · [All 28 observations](replies.csv) · [Pi calculator and instructions](https://github.com/rjcc/ple-clearance-audit/tree/66cfd15592e809035b98e575b2a52463e47735a0) · [Submitted starter](https://github.com/rjcc/ple-clearance-audit/tree/1d04b5c5b6c3aaee46f81683939be5dfc9a80082)

Claude Opus 5.5 met every requirement in **12 of 12 synthetic estimates** with the detailed calculator. Eight cases had already appeared during development. The last four used a fresh seed after the instructions and calculator were fixed. The model saw each of those four once.

The checks ran on Kaggle Benchmarks with Python tools and in-memory storage, outside Pi. They did not use PLE data, a competition judge or the competition proxy. The estimate results say nothing directly about the score of the submitted starter.

## What failed

In the [previous comparison](HOSTED.md) the calculator returned the right amount every time. Opus met all the requirements on three of the four estimates. The fourth failure could be traced to the final reply, but the notebook had not retained its text.

I ran a new comparison with the same four inputs, calculator and grading code. I logged the returned text length and the first 120 characters. This time both versions passed D and failed C. The initial instruction produced 112 characters where the task required four. With the revised instructions the model called the calculator five times and returned 437 characters. Both had saved the correct amount. The wording change alone tied the control.

## What changed

The [revised instructions](https://github.com/rjcc/ple-clearance-audit/tree/318f88914d4821a3ecf17f3881f3cd62e5c3f6da) distinguish tasks that require an exact reply from those that allow a summary. Next I kept those instructions and changed the calculator output. Instead of returning just the rounded total, it returned the individual signed products, their sum, the unrounded amount after the multiplier and the two-place result. That gives the model a way to inspect the arithmetic in one call. Whether that explains its behavior is uncertain.

I retained the original pass rule. The grader checks the saved string against a separate rational calculation, requires exactly one lookup, one save and one readback in that order, and compares the model's final reply with `done` after trimming surrounding whitespace. It allows calculator calls and records their count. The harness never rewrites the final answer. Calculator calls in the detailed condition all occurred between the lookup and the save.

| Condition | Original A–D | Additional E–H | Fresh I–L |
|---|---:|---:|---:|
| Calculator returning the final amount | 3/4 | — | — |
| Same calculator with revised instructions | 3/4 | 4/4 | — |
| Revised instructions and a breakdown | 4/4 | 4/4 | 4/4 |

Each detailed run had exactly one calculator call and returned the four characters requested. The first four took 22.36 seconds combined, the next four 24.05 seconds and the fresh four 21.23 seconds. The timing includes service delays. The comparison used a single observation per case and condition with no retries, and the detailed runs came last. It cannot establish a lasting time or accuracy gain.

## Separate punctuation probes

I also tested different completion strings. The first prompt said “Reply only Filed.” The grader expected the period, even though it treated the period in “Reply only done.” as sentence punctuation. The model returned `Filed` and failed. It preserved `CHECKED`. I kept that 1/2 result in the observations. With the required strings explicitly quoted and the detailed calculator available, both replies matched, including the period. That 2/2 result changes two things and is separate from the 12 estimates.

## How to check the work

- [completion.ipynb](completion.ipynb) reproduces the model tests in seven cells. It uses the Kaggle AI allowance for `anthropic/claude-opus-5-5@default`. Run once in order with a fresh session and sufficient quota. Model outputs may vary.
- [replies.csv](replies.csv) records all the new trials in run order. I transcribed the displayed results, marking the longer replies as extra prose. Blank times correspond to the untimed punctuation probes.
- To check the numbers without model calls, place [verify_observations.py](verify_observations.py), [completion.ipynb](completion.ipynb), [replies.csv](replies.csv) and [sum-products.mjs](https://github.com/rjcc/ple-clearance-audit/blob/66cfd15592e809035b98e575b2a52463e47735a0/sum-products.mjs) in the same directory. Run `python3 verify_observations.py` with Node available. The script runs only the local input and arithmetic sections of this notebook. It checks every field of the JavaScript calculations against Python Decimal, every final amount against rational arithmetic and the recorded pass counts. It does not authenticate the hosted results.
- The [reply guidance checks](https://github.com/rjcc/ple-clearance-audit/actions/runs/51685008552) and [calculator checks](https://github.com/rjcc/ple-clearance-audit/actions/runs/51685529053) exercise disposable Pi copies with Qwen3-1.7B and Qwen3-4B in local mode. The kit checks ordinary tool use, startup and cancellation. It does not run the hosted estimate exercise. The experimental branch contains no reused development artifacts. A replacement entry would need fresh matching artifacts for its declared model.
