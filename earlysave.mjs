// SPDX-License-Identifier: Apache-2.0
// Pi 1.1.0 tool_result hook. State is per task and never contains task data.
export function checkpoint(startMs, windowMs, clock = Date.now) {
  const start = Number(startMs), budget = Number(windowMs);
  const timed = Number.isFinite(start) && Number.isFinite(budget) && budget > 0;
  let count = 0, stage = 0;
  return event => {
    if (stage === 2 || event.parentToolCallId || !Array.isArray(event.content)) return;
    count++;
    const used = timed ? Math.max(0, clock() - start) / budget : 0;
    const closing = used >= 0.85;
    if (!closing && (stage || (count < 12 && used < 1 / 3))) return;
    stage = closing ? 2 : 1;
    const advice = closing
      ? "Finish now. Keep the last usable version, verify its destination and state any gaps."
      : "Save a complete supported first version if feasible. Stage locally until release conditions hold. Reopen key outputs. Check units, thresholds and source references. If continuing, start your next tool-call message with [CHECKPOINT] and briefly state verified results, saved paths and gaps. Keep the final answer in the requested format.";
    const left = timed ? " ~" + Math.max(0, Math.floor(budget * (1 - used) / 1000)) + "s left." : "";
    const note = {type: "text", text: "[Harness checkpoint." + left + "] " + advice};
    return {content: [...event.content, note], structuredContent: event.structuredContent};
  };
}

// Verify the size the task relay reports for each direct write. On longer
// sessions, sample up to eight small writes with an independent read.
// Bash and MCP writes are outside this scope. Never retry a write automatically.
export function guardedWrites(relay, startMs, windowMs, clock = Date.now) {
  let slots = 8, count = 0;
  const start = Number(startMs), budget = Number(windowMs);
  const timed = Number.isFinite(start) && Number.isFinite(budget) && budget > 0;
  return {
    observe(event) {
      if (!event.parentToolCallId && Array.isArray(event.content)) count++;
    },
    async write(path, content) {
      const bytes = Buffer.from(content, "utf8");
      const saved = await relay("write_file", {path, content_b64: bytes.toString("base64")});
      if (saved.size !== undefined && saved.size !== bytes.length) {
        throw new Error("Unexpected saved byte count. Inspect the destination before changing it.");
      }
      if (!slots || count < 12 || bytes.length > 256 * 1024 ||
          (timed && start + budget - clock() < 15000)) return;
      slots--;
      let read;
      try {
        read = await relay("read_file", {path}, 2000);
      } catch {
        // A failed independent read does not invalidate a successful write.
        return;
      }
      if (read.truncated || typeof read.content_b64 !== "string" ||
          !Buffer.from(read.content_b64, "base64").equals(bytes)) {
        throw new Error("Write acknowledged but readback differs. Inspect the current file before changing it.");
      }
    }
  };
}
