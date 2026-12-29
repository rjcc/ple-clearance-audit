import {test} from "node:test";
import assert from "node:assert/strict";
import {zipTool} from "./package-zip.mjs";
test("only an exclusive, verified and flagged archive issues a recovery receipt",async()=>{
  const digest="ef".repeat(32);
  const names=["matrix.md"];
  for(const [exclusive,warning,value,expected] of [
    [true,true,digest,true],[true,false,digest,false],
    [false,true,digest,false],[true,true,"bad",false],
  ]) {
    let received=[];
    const run=async()=>({exit_code:0,output:JSON.stringify({
      sizes:{"matrix.md":6},readback:{"matrix.md":"report"},
      review:warning?{"matrix.md":["Needs comparison"]}:{},draft_sha256:value
    })});
    const zip=zipTool(run,"packer","/lab","/lab/report.zip",exclusive,v=>received.push(v));
    const r=await zip.execute(1,{source_dir:"/lab",output_zip:"/lab/report.zip",filenames:names});
    assert.deepEqual(received,expected?[digest]:[]);
    assert.ok(!JSON.stringify(r).includes(digest));
  }
});
