// SPDX-License-Identifier: Apache-2.0
// node test-earlysave.mjs [path/to/unmodified/template/artifacts]
import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {join} from "node:path";
import {checkpoint} from "./earlysave.mjs";

const event = Object.freeze({
  content: Object.freeze([{type:"text", text:"original"}, {type:"image", data:"png"}]),
  structuredContent: {a: 17}, isError: true
});
const drive = (hook, n) => Array.from({length:n}, () => hook(event)).filter(Boolean);

test("one early checkpoint, even without a clock", () => {
  for (const ms of [undefined, "corrupt", 0, -1]) {
    const hook = checkpoint(0, ms);
    assert.equal(drive(hook, 11).length, 0);
    assert.match(hook(event).content.at(-1).text, /first version/);
    assert.equal(drive(hook, 200).length, 0);
  }
});
test("time overrides operation count, including startup latency", () => {
  let now = 1000;
  const hook = checkpoint("1000","90000", () => now);
  assert.equal(hook(event), undefined);
  now += 30000;
  assert.match(hook(event).content.at(-1).text, /60s left/);
  now += 46500;
  assert.match(hook(event).content.at(-1).text, /Finish now/);
  now -= 40000;
  assert.equal(drive(hook, 30).length, 0);
});
test("a late first result supersedes earlier guidance", () => {
  const hook = checkpoint(100, 3000, () => 5000);
  assert.match(hook(event).content.at(-1).text, /~0s left.*Finish now/);
  assert.equal(hook(event), undefined);
});
test("preserve data, leave error flag untouched, ignore nested tool calls", () => {
  const hook = checkpoint(0, 10000, () => 50);
  for (let i=0;i<20;i++) assert.equal(hook({...event,parentToolCallId:"1"}), undefined);
  assert.equal(drive(hook,11).length,0);
  const result = hook(event);
  assert.deepEqual(result.content.slice(0,-1), event.content);
  assert.equal(result.structuredContent, event.structuredContent);
  assert.equal("isError" in result,false);
  assert.equal(event.content.length,2);
});
test("independent tasks never share counters", () => {
  const a = checkpoint(), b = checkpoint();
  drive(a,11);
  assert.equal(b(event),undefined);
  assert.ok(a(event));
});

// Treat observed results as a proxy for top-level tool completions. No model calls.
// Read counts only. Do not copy files or replay commands from the benchmark.
if (process.argv[2]) test("replay public ATIF result counts", () => {
  const read = (...parts) => JSON.parse(readFileSync(join(process.argv[2],...parts),"utf8"));
  const rows = Object.entries(read("manifest.json").tasks).map(([name, task]) => {
    const hook = checkpoint();
    const {steps} = read(name,"trajectory.json");
    let at = 0, count = 0;
    for (const step of steps) {
      const n = step.observation?.results?.length ?? 0;
      count += n;
      if (drive(hook,n).length) at = step.step_id;
    }
    assert.equal(Boolean(at),count >= 12);
    return {name, at, count, last:steps.at(-1).step_id, empty:!Object.keys(task.files).length};
  });
  const empty = rows.filter(r=>r.empty);
  console.log("No captured files", empty);
  for (const k of [12,24,48,100]) {
    const coverage = group => group.filter(r=>r.count > k).length;
    console.log(k,"results, at least one more observed",coverage(rows),"/",rows.length,
                "empty",coverage(empty),"/",empty.length);
  }
});
