# Early save experiment

This is a development branch based on the [official Pi starter](https://github.com/physical-engineerings-last-exam/submission-template) and its published development traces. The starter's saved artifacts do not validate this modification. Use a clean working tree and regenerate all development artifacts before entering a changed harness.

## Why intervene early?

The foundation task explicitly requested an early, complete package. Its trace ends at step 73 with a tool call and no captured output. A suggested target of about 100 steps would have been too late. The witness package ends at step 22 with an authentication error and no captured file. A timing reminder cannot grant access or establish that timing caused either failure.

The Pi tool-result hook offers a checkpoint after twelve top-level results or one third of the process budget, whichever comes first. At 85% it asks for closeout. A late first result skips directly to closeout. The clock starts after configuration and accounts for the bridge's exit reserve. Both triggers wait for a tool result. They cannot interrupt a stalled request. Each adds a separate text block to an existing result without changing its structured payload, adding a request or writing files. The agent still decides what can responsibly be saved.

## Measured coverage

I replayed counts of observations by step in the 29 published ATIF traces. A threshold counts as reached with time to act only when at least one additional tool result was recorded. The trace format lacks reliable timestamps, so this tests count triggers alone. ATIF observations are a proxy for Pi tool completions. Several results can share one turn.

| Trigger after N results | Traces with another result | Of two with no captured files |
| ---: | ---: | ---: |
| 12 | 29 | 2 |
| 24 | 28 | 1 |
| 48 | 26 | 1 |
| 100 | 10 | 0 |

The 12-result trigger appeared between steps 6 and 13. Both empty-file runs crossed it at step 12, with 65 more recorded results for foundation and 11 for witness. This establishes an opportunity to prompt. It gives no measured improvement in task score. An early request could distract a successful agent, especially when a task requires more evidence before drafting.

## Reproduce

From the branch root with Node 24, run `node test-earlysave.mjs` for five offline tests. Append the path to the unmodified starter's `artifacts` directory for a read-only count replay. No recorded command is executed.

For a prospective comparison, run the same model and budgets with and without the hook. Measure the first usable deliverable, final reward, frequency of missing files, token cost and any premature releases. Hold out the routing failures as a negative control because both already produced a script. Run the organizer's kit checks and regenerate outputs before considering a submission.
