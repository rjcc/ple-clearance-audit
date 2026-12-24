# Live model tests

[Opus follow-up with the detailed calculator](REPLIES.md) · [Reproduction notebook](completion.ipynb) · [All 28 follow-up observations](replies.csv)

[Hosted Opus and Gemini results](HOSTED.md) · [Kaggle Benchmarks notebook](hosted.ipynb) · [Estimate observations](estimates.csv)

## Local open-model tests

[Results and limitations](RESULTS.md) · [Kaggle writeup](https://www.kaggle.com/competitions/physical-engineerings-last-exam/writeups/the-missing-120-mm)

This branch compares [the starter](https://github.com/rjcc/ple-clearance-audit/tree/1d04b5c5b6c3aaee46f81683939be5dfc9a80082) and [the handoff candidate](https://github.com/rjcc/ple-clearance-audit/tree/a7f5a2db7c08595879e966bac2b34d8e21d735e5). It contains validation scripts only. Neither the validation configuration nor this branch belongs in an entry.

The workflow uses the [official kit](https://github.com/google-research/ple/tree/40357c967e22240509792623c54ffd4a61e044d3) and [local model protocol](https://github.com/google-research/ple/blob/40357c967e22240509792623c54ffd4a61e044d3/docs/local-models.md). In disposable copies, it leaves the runtime code intact, omits the development artifacts and replaces the model setting with [Qwen3-1.7B Q8_0](https://huggingface.co/Qwen/Qwen3-1.7B-GGUF) or [Qwen3-4B Q8_0](https://huggingface.co/Qwen/Qwen3-4B-GGUF) on [llama.cpp](https://github.com/ggml-org/llama.cpp/releases/tag/b13705). The server runs on CPU with tools enabled. The key is random, process-local and expires with the runner. No hosted model service is used.

The official checker tests startup, a real model response, file creation, MCP tool use and cancellation. Inspect each stage in the logs. The official kit marks an own-model run ineligible for direct submission even if all tests pass. This measures basic operation, not a development score or validation of Opus. The open-model copies never go to Kaggle.

To reproduce, run the steps in [.github/workflows/live.yml](.github/workflows/live.yml) on a clean Ubuntu 24.04 machine with Docker. The two extra test files exercise the checkpoint policy, bounded readbacks and interrupted responses independently of generation. Code under Apache 2.0. Credit to Google and the PLE authors for the starter and test kit.

## Paired interruption study

Run `python recovery.py PATH_TO_CHECKOUT starter` or `python recovery.py PATH_TO_CHECKOUT handoff` in an environment with the checkout’s Python requirements installed. See the exact checkout hashes in [.github/workflows/recovery.yml](.github/workflows/recovery.yml). This test opens a loopback WebSocket and feeds the two actual Pi event parsers the same synthetic replies. It sends cancellation after a new tool preamble, error, truncated message, aborted message or silent tool call. Three ordinary controls require the exact final answer, including a newer answer superseding the checkpoint.

The test gives both versions a checkpoint. It measures retention conditional on an earlier summary existing. It does not estimate whether a model would supply a useful summary, how often these events occur or how task reward would change.

## Tool discovery experiment

[Initial comparison](https://github.com/rjcc/ple-clearance-audit/actions/runs/51670606790) and [checkpoint study](https://github.com/rjcc/ple-clearance-audit/actions/runs/51670973701) use the first handoff implementation. The next version keeps that logic and adds direct registration of tools whose names match up to twelve backticked identifiers in the instruction. Other tools stay discoverable on demand. A prompt asks the agent to use successful tool responses and respect exact output instructions. We compare the complete changes together. The live checks do not isolate each component's effect.

## Guarded writes and deadlines

The [tool discovery comparison](https://github.com/rjcc/ple-clearance-audit/actions/runs/51671287652) still showed a tool identifier copied as a value with the smaller model. The next revision challenges a direct write of a bare, unambiguous MCP name once, leaving the choice to the model. No task names or file paths are built into the check. It also preserves final answers ahead of checkpoints, handles interrupted relay responses and caps shell execution by remaining time. Run the two open-model checks on this combined change. Look at individual stage results, since an MCP warning does not make the official checker exit nonzero.

## Independent engineering examples

[lab.py](lab.py) uses the pinned kit for isolated workspaces and transport. It supplies its own exercises and checks, separate from the unmodified kit run. Both Pi versions get the same two requests per model. The first requires subtracting two liner thicknesses. The second requires retrieving a motor rating among three similar identifiers from an invented register. The server logs whether the tool was called. Each exercise requires a completed session, the exact integer in the specified file after trimming surrounding whitespace and a final reply of “done”. The voltage exercise also requires a recorded tool invocation. The tests report each component even on failure. These small, single-run examples do not estimate a PLE score.

The workflow uses a new runner per model and harness, with no HF login, gated tasks, training, judging API or uploaded output artifacts. The transport and local server stub are adapted from Google Research's [kit.check](https://github.com/google-research/ple/blob/40357c967e22240509792623c54ffd4a61e044d3/kit/check.py) under Apache 2.0.

## Transcribing one value

In the [earlier 1.7B trial](https://github.com/rjcc/ple-clearance-audit/actions/runs/51672052961/job/159726572370) a warning on its own led to a repeat write of the same identifier. The next trial shows a quoted content argument for a single short measurement or identifier after a successful lookup. It never edits the model's arguments. The independent engineering tests are pinned to [the previous guard](https://github.com/rjcc/ple-clearance-audit/tree/4ad98d9f74724f0d9ef391aec1c89f57a8f394c1). The original lookup test remains unmodified.