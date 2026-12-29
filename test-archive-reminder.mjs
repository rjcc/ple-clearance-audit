import {checkpoint} from "./earlysave.mjs";
import test from "node:test";
import assert from "node:assert/strict";
test("ZIP reminder keeps the agent on the file task instead of asking for a progress turn",()=>{
  let clock=400;
  const remind=checkpoint(0,1000,()=>clock,true);
  const event={content:[{type:"text",text:"ok"}]};
  const note=remind(event).content.at(-1).text;
  assert.match(note,/create the ZIP/);
  assert.doesNotMatch(note,/\[CHECKPOINT\]/);
  assert.equal(remind(event),undefined);
  clock=901;
  assert.match(remind(event).content.at(-1).text,/Finish now/);
});
