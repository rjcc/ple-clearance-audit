# Pi with checkable decimal estimates

This experimental revision builds on the [conditional reply version](https://github.com/rjcc/ple-clearance-audit/tree/318f88914d4821a3ecf17f3881f3cd62e5c3f6da). Its `sum_products` tool returns the exact signed products, their subtotal, the unrounded result after applying the multiplier and the rounded total as a JSON object. The inputs and the final half-up rounding rule are unchanged. A reviewer can inspect the arithmetic without calling the calculator for each intermediate step. The tool does not decide which rows belong, compare with expected answers or write the model's reply.

## Inherited reply guidance

The previous experiment changed the final response guidance in [the calculator candidate](https://github.com/rjcc/ple-clearance-audit/tree/f340fc022708f7c5d0a3eb9ede1e7043027afedd). Its earlier instructions asked for a summary even when the task prescribed an exact response. The revised instructions make the summary conditional, ask the agent to wait for tool results and discourage repeated writes. If verification fails, the agent should report the problem.

The harness never fabricates a completion string or repairs a model response to pass the test. This branch needs its own PLE evaluation before use. The submitted starter stays separate.

## Inherited calculator

The previous experiment added one calculator to the [handoff version](https://github.com/rjcc/ple-clearance-audit/tree/a7f5a2db7c08595879e966bac2b34d8e21d735e5). The model can call `sum_products` for estimates requiring two decimal places. It supplies 1 to 32 pairs of quantity and rate as JSON strings plus an overall decimal multiplier. Inputs can have signs, up to ten integer digits and eight fractional digits. The tool uses fixed-point integer arithmetic, including credits, and rounds only the final value to two places with half ties away from zero. It cannot choose the correct items, identify units or decide when the rounding rule applies.

## Inherited recovery and readback

Experimental implementation for [The Missing 120 mm](https://www.kaggle.com/competitions/physical-engineerings-last-exam/writeups/the-missing-120-mm). Based on [Google's official Pi starter](https://github.com/physical-engineerings-last-exam/submission-template) and retained under Apache 2.0. The [active reference](https://github.com/rjcc/ple-clearance-audit/tree/1d04b5c5b6c3aaee46f81683939be5dfc9a80082) stays separate.

- When MCP servers are present, expose up to twelve explicitly backticked identifiers directly if the server actually offers them. Let Pi's tool search discover the remaining tools. Teach the agent to wait for returned values before preparing a dependent output. The rule changes discoverability only and never calls tools automatically. See [Pi 1.1.0 MCP tool exposure](https://github.com/earendil-works/pi/blob/v1.1.0/packages/coding-agent/docs/mcp.md#control-tool-exposure).
- Preserve a completed answer or an explicit checkpoint when a later turn only starts a tool call, ends in an error or runs out of tokens. Accept a newer completed answer.
- Prompt for a supported first version after 12 top-level results or a third of the usable time. Request closeout at 85%. The hook only attaches text to tool results.
- Check acknowledged byte counts for writes through the Pi file tools. Sample at most eight small writes in longer sessions for independent readback. A read timeout skips verification. The hook never repeats a write. Bash and MCP output are outside this check.
- When a direct write consists solely of an unambiguous MCP tool identifier, pause once per identifier (up to eight per session) to check for a premature write. The model can still deliberately write the name. The guard never substitutes output or issues calls. For a successful single-token result of up to 80 characters, show a quoted example of the content argument for exact copying. Keep only the most recent eligible value in session memory, clearing it on the next top-level result. Do not interpret returned text as a command. A legitimate identifier can cost one extra turn.
- Rank completed replies ahead of checkpoints and progress. Preserve the exact whitespace of completed text and reject truncated checkpoints.
- Leave 20% of remaining shell time, at most 30 seconds, for a reply. A one-second command is allowed with a full second left. Reject incomplete relay responses instead of waiting indefinitely.

The provider selection, Pi version and declared model match the starter. This branch contains no reused development artifacts. It needs fresh development runs and validation before it can be entered. The [local smoke workflow](https://github.com/rjcc/ple-clearance-audit/tree/live-tests) tests an open model in a disposable copy. It cannot establish the sponsored model's performance.
