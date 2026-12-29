import test from "node:test";
import assert from "node:assert/strict";
import {zipTool} from "./package-zip.mjs";
const args={source_dir:"draft", output_zip:"result.zip", filenames:["table.xlsx"]};
function fake(review){
  return zipTool(async()=>({exit_code:0,output:JSON.stringify({
    sizes:{"table.xlsx":45},readback:{},review
  })}),"x","/lab");
}
test("warn before declaring success",async()=>{
  const review={"table.xlsx":["Check repeated entries."]};
  const result=await fake(review).execute("id",args);
  assert.deepEqual(result.details.review,review);
  assert.match(result.content[0].text,/^Draft ZIP saved.*Check repeated entries/);
});
test("reject unverifiable findings",async()=>{
  for (const review of [[],null,{"other.xlsx":["x"]},{"table.xlsx":[1]},{"table.xlsx":[]},{"table.xlsx":["x".repeat(355)]}])
    await assert.rejects(fake(review).execute("id",args),/Invalid content review/);
});
test("preserve the original successful receipt",async()=>{
  const result=await fake(undefined).execute("id",args);
  assert.match(result.content[0].text,/^Archive bytes match/);
});

import {deliveryTools} from "./stage.mjs";
test("last write with warnings produces a draft notice", async()=>{
  const packer=fake({"table.xlsx":["Column E is empty."]});
  const wrap=deliveryTools("/home","/home/out/result.zip",["table.xlsx"],packer);
  const writer=wrap({name:"workbook",async execute(){return {content:[]}}});
  const res=await writer.execute("id",{output:"table.xlsx"});
  const msg=res.content.map(x=>x.text).join(" ");
  assert.match(msg,/archive is a draft/);
  assert.match(msg,/Column E/);
  assert.doesNotMatch(msg,/Confirm its contents/);
});
