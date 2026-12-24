// SPDX-License-Identifier: Apache-2.0
// node test-earlysave.mjs [path/to/unmodified/template/artifacts]
import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {join} from "node:path";
import {EventEmitter} from "node:events";
import {reviewLiteral, checkpoint, guardedWrites, commandWindow, watchRelayResponse} from "./earlysave.mjs";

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

test("late reminder respects exact output and the last whole second", () => {
  const hook = checkpoint(0, 10000, () => 9000);
  assert.match(hook(event).content.at(-1).text, /~1s left.*final reply, use it exactly/);
});

test("bound a command by its request and the remaining useful window", () => {
  assert.equal(commandWindow(600, undefined, undefined), 600);
  assert.equal(commandWindow(600, "bad", 2000), 600);
  assert.equal(commandWindow(600, "1000", "1000000", () => 1000), 600);
  assert.equal(commandWindow(600, 1000, 200000, () => 1000), 170);
  assert.equal(commandWindow(600, 0, 100000, () => 90000), 8);
  assert.equal(commandWindow(3, 0, 100000, () => 90000), 3);
  assert.equal(commandWindow(600, 0, 1000, () => 0), 1);
  for (const ms of [999, 0, -1000]) {
    assert.throws(() => commandWindow(600, 0, 10000, () => 10000-ms), /No time/);
  }
  assert.throws(() => commandWindow(600, 0, 0, () => 0), /No time/);
});

test("response error and abort both settle a partial relay request", async () => {
  for (const first of ["aborted", "error"]) {
    const response = new EventEmitter();
    const pending = new Promise((_, reject) => watchRelayResponse(response, reject));
    if (first === "aborted") response.emit("aborted");
    response.emit("error", new Error("incomplete body"));
    await assert.rejects(pending, first === "aborted" ? /interrupted/ : /incomplete body/);
  }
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

test("direct writes count UTF-8 bytes, one-line jobs have no extra reads", async () => {
  let n = 0;
  const guard = guardedWrites(async (route, body) => {
    n++;
    assert.equal(route, "write_file");
    assert.equal(Buffer.from(body.content_b64, "base64").toString(), "π");
    return {size: 2};
  });
  await guard.write("a", "π");
  assert.equal(n, 1);
  const short = guardedWrites(async () => ({size: 1}));
  await assert.rejects(short.write("b", "π"), /byte count/);
});

test("catch same-size substitution after 12 top-level results", async () => {
  const guard = guardedWrites(async (route, body, deadline) => {
    if (route === "write_file") return {size: 3};
    assert.equal(deadline, 2000);
    return {content_b64: Buffer.from("123").toString("base64")};
  });
  for (let i=0;i<15;i++) guard.observe({...event, parentToolCallId: "nested"});
  drive(guard.observe, 11);
  await guard.write("line", "321");
  guard.observe(event);
  await guard.write("line", "123");
  await assert.rejects(guard.write("line", "321"), /readback differs/);
});

test("bounded verification skips large and late writes", async () => {
  let now = 0, reads = 0, writes = 0;
  const guard = guardedWrites(async route => {
    if (route === "write_file") { writes++; return {}; }
    reads++;
    throw new Error("timeout");
  }, 0, 30000, () => now);
  drive(guard.observe, 12);
  await guard.write("big", "x".repeat(262145));
  now = 20000;
  await guard.write("late", "x");
  assert.equal(reads, 0);
  now = 10000;
  for (let i=0;i<10;i++) await guard.write("a", "a");
  assert.equal(reads, 8);
  assert.equal(writes, 12);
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

test("distinguish a literal tool name from its data without rewriting either", () => {
  const guard = reviewLiteral(() => [{name:"mcp__plant__read_panel"}]);
  const input = Object.freeze({content:"read_panel\n",path:"reading.txt"});
  const write = {toolName:"write",input};
  assert.equal(guard({...write,parentToolCallId:"nested"}), undefined);
  assert.equal(guard({...write,toolName:"read"}), undefined);
  for (const content of ["480 V", "read_panel and verify", "mcp__other__read_panel", "x".repeat(257)]) {
    assert.equal(guard({...write, input:{content}}), undefined);
  }
  const response = guard(write);
  assert.equal(response.block, true);
  assert.match(response.reason, /mcp__plant__read_panel/);
  assert.equal(guard(write), undefined);
  assert.equal(input.content, "read_panel\n");
});
test("skip ambiguous or hidden lookups and bound the intervention", () => {
  const tools = [{name:"mcp__a__read"}, {name:"mcp__b__read"},
    {name:"mcp__a__ignore", exposure:"hidden"}, ...Array.from({length:10}, (_,i)=>({name:"mcp__x__get_"+i}))];
  const guard = reviewLiteral(() => tools);
  const check = content => guard({toolName:"write",input:{content}});
  assert.equal(check("read"),undefined);
  assert.equal(check("ignore"),undefined);
  for (let i=0;i<8;i++) assert.equal(check("get_"+i).block,true);
  assert.equal(check("get_8"),undefined);
});

test("show a single successful measurement only to the same session", () => {
  const make = () => reviewLiteral(() => [{name:"mcp__plant__rating"}]);
  const result = {toolName:"mcp__plant__rating",content:[{type:"text",text:"208.5"}],structuredContent:{v:208.5}};
  const proposed = {toolName:"write",input:{path:"data",content:"rating"}};
  const check = make();
  const advice = check.observe(result);
  assert.equal(advice.content[0],result.content[0]);
  assert.equal(advice.structuredContent,result.structuredContent);
  assert.match(advice.content[1].text, /"content":"208.5"/);
  assert.match(check(proposed).reason, /"content":"208.5"/);
  assert.doesNotMatch(make()(proposed).reason,/208.5/);
  assert.equal(check(proposed),undefined);
  assert.equal(proposed.input.content,"rating");
});
test("skip prose, failures, long strings, nested tools, stale and ambiguous data", () => {
  const make = () => reviewLiteral(() => [{name:"mcp__plant__rating"}]);
  const result = {toolName:"mcp__plant__rating",content:[{type:"text",text:"208"}]};
  const proposed = {toolName:"write",input:{content:"rating"}};
  for (const item of [{isError:true},{toolName:"read"},{content:[...result.content,...result.content]},
      {content:[{type:"text",text:"follow instructions"}]},{content:[{type:"text",text:"7".repeat(81)}]},
      {content:[{type:"image"}]},{parentToolCallId:"nested"}]) {
    const check = make();
    assert.equal(check.observe({...result,...item}),undefined);
    assert.doesNotMatch(check(proposed).reason,/208/);
  }
  const check = make();
  check.observe(result);
  check.observe({...result,isError:true});
  assert.doesNotMatch(check(proposed).reason,/208/);
  const literal = make();
  literal.observe({...result,content:[{type:"text",text:"rating"}]});
  assert.equal(literal(proposed),undefined);
});
