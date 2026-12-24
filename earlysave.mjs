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
      : "Before more exploration, save a complete supported first version if feasible. Stage locally until all required release conditions hold. Never invent missing facts.";
    const left = timed ? " ~" + Math.max(0, Math.floor(budget * (1 - used) / 1000)) + "s left." : "";
    const note = {type: "text", text: "[Harness checkpoint." + left + "] " + advice};
    return {content: [...event.content, note], structuredContent: event.structuredContent};
  };
}
