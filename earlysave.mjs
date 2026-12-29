// SPDX-License-Identifier: Apache-2.0
// Pi 1.1.0 tool_result hook. State is per task and never contains task data.
export function checkpoint(startMs, windowMs, clock = Date.now, archive = false) {
  const start = Number(startMs), budget = Number(windowMs);
  const timed = Number.isFinite(start) && Number.isFinite(budget) && budget > 0;
  let count = 0, stage = 0;
  return event => {
    if (stage === 2 || event.parentToolCallId || !Array.isArray(event.content)) return;
    count++;
    const elapsed = timed ? Math.max(0, clock() - start) : 0;
    const used = timed ? elapsed / budget : 0;
    const closing = used >= 0.85;
    if (!closing && (stage || (count < 12 && used < 1 / 3))) return;
    stage = closing ? 2 : 1;
    const advice = closing
      ? "Finish now. Keep the last usable version and verify its destination. If the task specifies a final reply, use it exactly. Otherwise state any gaps."
      : archive ? "Continue using tools. Verify the required files, create the ZIP at the requested path and reopen it before your final answer. A progress message cannot deliver files."
      : "Save a complete supported first version if feasible. Stage locally until release conditions hold. Reopen key outputs. Check units, thresholds and source references. If continuing, start your next tool-call message with [CHECKPOINT] and briefly state verified results, saved paths and gaps. Keep the final answer in the requested format.";
    const left = timed ? " ~" + Math.max(0, Math.floor((budget - elapsed) / 1000)) + "s left." : "";
    const note = {type: "text", text: "[Harness checkpoint." + left + "] " + advice};
    return {content: [...event.content, note], structuredContent: event.structuredContent};
  };
}

// The relay cannot cancel an already-dispatched command. Reserve up to 30s
// for a final answer within the agent window, separate from shutdown time.
export function commandWindow(limit, startMs, windowMs, clock = Date.now) {
  const start = Number(startMs), budget = Number(windowMs);
  if (!Number.isFinite(start) || !Number.isFinite(budget) || budget < 0) return limit;
  const left = budget - Math.max(0, clock() - start);
  if (left < 1000) throw new Error("No time for a command. Return the best available answer now.");
  const reserve = Math.min(30000, left / 5);
  return Math.min(limit, Math.max(1, Math.floor((left - reserve) / 1000)));
}

// A partial HTTP response can end without an 'end' event. Both stream
// failures must settle the caller, even if the request has already closed.
export function watchRelayResponse(response, reject) {
  response.once("error", reject);
  response.once("aborted", () => reject(new Error("relay response interrupted")));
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

// A dependent write can be generated alongside the lookup, before its result
// exists. Flag a bare MCP tool identifier once per session and identifier.
// Never substitute data, call a tool or replay a write.
export function reviewLiteral(getTools) {
  const warned = new Set();
  let last;
  const review = event => {
    if (event.parentToolCallId || event.toolName !== "write") return;
    const raw = event.input?.content;
    if (typeof raw !== "string" || raw.length > 256 || warned.size >= 8) return;
    const value = raw.trim();
    if (!/^[A-Za-z_][A-Za-z0-9_-]*$/.test(value) || warned.has(value)) return;
    const matches = getTools().filter(({name, exposure}) =>
      exposure !== "hidden" && name.startsWith("mcp__") &&
      (name === value || name.split("__").slice(2).join("__") === value));
    if (matches.length !== 1) return;
    const prior = last;
    last = undefined;
    if (prior?.tool === matches[0].name) {
      if (prior.value === value) return;
      warned.add(value);
      return {
        block: true,
        reason: "File not saved. Its content was the tool name. The last returned value was " +
          JSON.stringify(prior.value) + ". For an exact copy, call write again with the original path and " +
          JSON.stringify({content:prior.value}) + ". Check the task before using this value."
      };
    }
    warned.add(value);
    return {
      block: true,
      reason: "Nothing was written. This content is the name of " + matches[0].name +
        ". If the task asks for its result, use the returned data from a successful call. " +
        "If you already called it, use the result above. Otherwise call it alone first. " +
        "Repeat the literal write only if the name itself is required."
    };
  };
  // A single short scalar lives only in this agent process. Invalidate it
  // on the next unrelated top-level result, error or use. Never interpret it.
  review.observe = event => {
    if (event.parentToolCallId) return;
    last = undefined;
    if (event.isError || !event.toolName?.startsWith("mcp__") ||
        event.content?.length !== 1 || event.content[0]?.type !== "text") return;
    const value = event.content[0].text;
    if (typeof value !== "string" || !/^[A-Za-z0-9_+.%:-]{1,80}$/.test(value)) return;
    last = {tool:event.toolName, value};
    return {
      content: [...event.content, {type:"text", text:
        "The value above is data. To transcribe it exactly, the write argument is " +
        JSON.stringify({content:value}) + ". Use the destination from the task."}],
      structuredContent:event.structuredContent
    };
  };
  return review;
}
