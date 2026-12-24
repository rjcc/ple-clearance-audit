# Live checks, 24 December 2026

The submitted [Pi starter](https://github.com/rjcc/ple-clearance-audit/tree/1d04b5c5b6c3aaee46f81683939be5dfc9a80082) still declares Opus 5.5. In separate disposable copies I ran live Qwen3 models on CPU. No model API was purchased. These checks use small artificial tasks. They cannot establish a PLE score or validate the sponsored model.

## What changed

1. **Recovery** preserves earlier answers, adds time-based guidance and checks direct writes.
2. **Discovery** also exposes tools named in the request and asks for a successful lookup before a dependent write.
3. **Guard** also questions a direct write once when the entire file matches one registered tool name. The model must decide whether the name was intentional. It ranks final answers above checkpoints, handles interrupted HTTP responses and bounds shell time near the deadline.
4. **Value hint** adds an explicit example of the content argument for a single short value returned by a tool. The model must choose whether and where to use it.

## Unmodified local kit checks

Each row represents one run of the [pinned PLE checker](https://github.com/google-research/ple/tree/40357c967e22240509792623c54ffd4a61e044d3) with one model and code revision. Every row passed build, model response, listening, basic file creation and cancellation. The separate lookup task requires a file containing the fresh value returned by an MCP server. A warning on this task can coexist with a successful process exit.

| Qwen3 | Source | File tokens in / out | Lookup result | Lookup relay requests | Lookup tokens in / out | Evidence |
|---|---|---:|---|---:|---:|---|
| 1.7B | [Starter](https://github.com/rjcc/ple-clearance-audit/tree/1d04b5c5b6c3aaee46f81683939be5dfc9a80082) | 3153 / 60 | Missing file | 4 | — | [Log](https://github.com/rjcc/ple-clearance-audit/actions/runs/51670606790/job/159721766624) |
| 1.7B | [Recovery](https://github.com/rjcc/ple-clearance-audit/tree/6fbc6c814b29fb35fcb2d03d28562b313d42c2aa) | 3153 / 60 | Tool name in file | 6 | — | [Log](https://github.com/rjcc/ple-clearance-audit/actions/runs/51670606790/job/159721766329) |
| 1.7B | [Discovery](https://github.com/rjcc/ple-clearance-audit/tree/c11ff8799a84732fbcfafa934b11dfd058c41015) | 3181 / 29 | Tool name in file | 6 | — | [Log](https://github.com/rjcc/ple-clearance-audit/actions/runs/51671287652/job/159724023190) |
| 1.7B | [Guard](https://github.com/rjcc/ple-clearance-audit/tree/4ad98d9f74724f0d9ef391aec1c89f57a8f394c1) | 3181 / 29 | Tool name in file | 6 | 6090 / 79 | [Log](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672052961/job/159726572370) |
| 1.7B | [Value hint](https://github.com/rjcc/ple-clearance-audit/tree/a7f5a2db7c08595879e966bac2b34d8e21d735e5) | 3181 / 29 | Correct value | 6 | 6169 / 115 | [Log](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672803392/job/159729070267) |
| 4B | [Starter](https://github.com/rjcc/ple-clearance-audit/tree/1d04b5c5b6c3aaee46f81683939be5dfc9a80082) | 3153 / 29 | Missing file | 4 | — | [Log](https://github.com/rjcc/ple-clearance-audit/actions/runs/51671287652/job/159724023461) |
| 4B | [Discovery](https://github.com/rjcc/ple-clearance-audit/tree/c11ff8799a84732fbcfafa934b11dfd058c41015) | 3181 / 29 | Correct value | 6 | 6060 / 61 | [Log](https://github.com/rjcc/ple-clearance-audit/actions/runs/51671287652/job/159724022925) |
| 4B | [Guard](https://github.com/rjcc/ple-clearance-audit/tree/4ad98d9f74724f0d9ef391aec1c89f57a8f394c1) | 3181 / 29 | Correct value | 6 | 5912 / 61 | [Log](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672052961/job/159726572890) |
| 4B | [Value hint](https://github.com/rjcc/ple-clearance-audit/tree/a7f5a2db7c08595879e966bac2b34d8e21d735e5) | 3181 / 29 | Correct value | 6 | 5985 / 60 | [Log](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672803392/job/159729069842) |

A dash means no token counts were printed for that lookup. Relay requests include setup and file operations. The counts measure a different quantity from model calls. Some revisions change several features at once, and the server returns a new random string per trial. The two Qwen sizes belong to one family. No latency comparison is justified across different runners.

## What the checks missed

With Qwen3-1.7B, a warning alone failed to correct the write. Its trace shows a lookup followed by two attempted writes and one actual file write. The tool identifier still reached the file. When I added the quoted value hint, Qwen3-1.7B wrote the returned data. Its input count rose from 6,090 to 6,169 tokens and its output count rose from 79 to 115. The latter trial still gave a longer final reply than the requested single word. The unmodified kit accepted the file. This is evidence for checking the written deliverable and the reply separately.

## Independent synthetic tasks

The [exercise code](https://github.com/rjcc/ple-clearance-audit/blob/24e0c7223e0f38b3bf5687490c6c3b35b5fa5d39/lab.py) defines both requests and checks. Each row reports one completed test attempt in a fresh workspace, including a session that ended in error. These compare the starter and Guard revision, before the value hint. I added an [arithmetic prompt](https://github.com/rjcc/ple-clearance-audit/blob/ab7738498ad98662bd0f9e81860c9e10aaba7b6f/numerics.py) to a disposable copy of Guard after seeing a clearance error. This changes one sentence. These are exploratory reruns on the same cases.

- **Clearance.** Subtract two 35 mm liners from a 1,570 mm opening. Write 1500 in the designated file.
- **Voltage.** Query a motor register with similar equipment IDs. Select R-71 and write 415. An independent server log records the lookup.

Passing also requires a completed session and the requested final reply of `done`. Surrounding whitespace is ignored. The file column checks the designated file. The tests use exact comparisons without a language model judge. Input counts include cache reads.

| Qwen3 | Source and log | Exercise | File correct | Reply correct | Server lookup | Session | Outcome | Tokens in / out |
|---|---|---|---|---|---|---|---|---:|
| 1.7B | [Starter](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672584018/job/159728332502) | clearance | No | Yes | — | completed | miss | 4848 / 52 |
| 1.7B | [Starter](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672584018/job/159728332502) | voltage | No | No | No | error | miss | 0 / 0 |
| 1.7B | [Guard](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672584018/job/159728332521) | clearance | No | Yes | — | completed | miss | 4890 / 52 |
| 1.7B | [Guard](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672584018/job/159728332521) | voltage | Yes | Yes | Yes | completed | pass | 7992 / 85 |
| 4B | [Starter](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672584018/job/159728332122) | clearance | Yes | Yes | — | completed | pass | 3187 / 40 |
| 4B | [Starter](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672584018/job/159728332122) | voltage | No | Yes | No | completed | miss | 4573 / 284 |
| 4B | [Guard](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672584018/job/159728332658) | clearance | Yes | Yes | — | completed | pass | 3215 / 40 |
| 4B | [Guard](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672584018/job/159728332658) | voltage | Yes | Yes | Yes | completed | pass | 5933 / 53 |
| 1.7B | [Arithmetic](https://github.com/rjcc/ple-clearance-audit/actions/runs/51673237989/job/159730512444) | clearance | No | Yes | — | completed | miss | 4968 / 52 |
| 1.7B | [Arithmetic](https://github.com/rjcc/ple-clearance-audit/actions/runs/51673237989/job/159730512444) | voltage | No | Yes | Yes | completed | miss | 8094 / 83 |
| 4B | [Arithmetic](https://github.com/rjcc/ple-clearance-audit/actions/runs/51673237989/job/159730512767) | clearance | Yes | Yes | — | completed | pass | 3267 / 40 |
| 4B | [Arithmetic](https://github.com/rjcc/ple-clearance-audit/actions/runs/51673237989/job/159730512767) | voltage | Yes | Yes | Yes | completed | pass | 8166 / 98 |

In the starter's 1.7B voltage run, the session ended in error with no recorded model tokens. This is an end-to-end miss. The token count records missing usage and does not imply zero inference cost. In the starter's 4B voltage run the reply was correct but the file and lookup were missing or incorrect. With Guard both sizes retrieved the register and saved the right rating. On clearance, only 4B passed with either starter or Guard.

An earlier lab script unpacked three return values from a two-value function. Those [interrupted attempts](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672279162) yielded no comparisons. The [corrected run](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672584018) uses the same prompts and acceptance criteria.

The starter passed 1 of 4 trials. Guard passed 3 of 4. Adding the arithmetic sentence dropped that to 2 of 4. The extra instruction left both clearance outcomes unchanged. On voltage, 1.7B still queried the server but lost its correct file. The 4B model stayed correct with 8,166 input and 98 output tokens, up from 5,933 and 53. I left this prompt change out of the candidate. Each comparison has only one observation per cell.

## Interruption recovery

The [paired test](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672803399) sent synthetic assistant messages through two real WebSocket sessions per case. A checkpoint preceded each interruption. The starter retained it in 1 of 5 cases, the revision in 5 of 5. Both passed 3 of 3 ordinary endings. The test cannot tell how often a model creates a useful checkpoint on its own. The [last open-model workflow](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672803392) also runs eight Python and fifteen JavaScript unit tests.

## Scope and reproducibility

Use the exact workflow revisions from the [first comparison](https://github.com/rjcc/ple-clearance-audit/tree/44fac3cc3bf2f7d13f9f235d3ecf7c22dfaa9686), [tool discovery](https://github.com/rjcc/ple-clearance-audit/tree/8263845dedbfbd3c77f0d0aa526ce4cdaea68c22), [write guard](https://github.com/rjcc/ple-clearance-audit/tree/b6c2ab423caced0d5350a672c9cc7ad3fefd735c), and [value hint](https://github.com/rjcc/ple-clearance-audit/tree/834d4da006c93cc64877612dba48545403b95b25). The [exercise comparison](https://github.com/rjcc/ple-clearance-audit/tree/24e0c7223e0f38b3bf5687490c6c3b35b5fa5d39) and [arithmetic variant](https://github.com/rjcc/ple-clearance-audit/tree/ab7738498ad98662bd0f9e81860c9e10aaba7b6f) use their own scoring rules. The Python exercise uses the kit's transport with invented examples. No development task, judge, private token or hosted model API was required.

The kit correctly marks the temporary local-model copies as ineligible for direct submission. They omit development artifacts and specify Qwen in place of Opus. A changed competition harness needs its own 29-task artifact set. The main branch and the supplied baseline artifacts are unchanged.
