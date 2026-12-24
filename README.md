# Pi with interruption recovery and file readback

Experimental implementation for [The Missing 120 mm](https://www.kaggle.com/competitions/physical-engineerings-last-exam/writeups/the-missing-120-mm). Based on [Google's official Pi starter](https://github.com/physical-engineerings-last-exam/submission-template) and retained under Apache 2.0. The [active reference](https://github.com/rjcc/ple-clearance-audit/tree/1d04b5c5b6c3aaee46f81683939be5dfc9a80082) stays separate.

- When MCP servers are present, expose up to twelve explicitly backticked identifiers directly if the server actually offers them. Let Pi's tool search discover the remaining tools. Teach the agent to wait for returned values before preparing a dependent output. The rule changes discoverability only and never calls tools automatically. See [Pi 1.1.0 MCP tool exposure](https://github.com/earendil-works/pi/blob/v1.1.0/packages/coding-agent/docs/mcp.md#control-tool-exposure).
- Preserve a completed answer or an explicit checkpoint when a later turn only starts a tool call, ends in an error or runs out of tokens. Accept a newer completed answer.
- Prompt for a supported first version after 12 top-level results or a third of the usable time. Request closeout at 85%. The hook only attaches text to tool results.
- Check acknowledged byte counts for writes through the Pi file tools. Sample at most eight small writes in longer sessions for independent readback. A read timeout skips verification. The hook never repeats a write. Bash and MCP output are outside this check.

The provider selection, Pi version and declared model match the starter. This branch contains no reused development artifacts. It needs fresh development runs and validation before it can be entered. The [local smoke workflow](https://github.com/rjcc/ple-clearance-audit/tree/live-tests) tests an open model in a disposable copy. It cannot establish the sponsored model's performance.
