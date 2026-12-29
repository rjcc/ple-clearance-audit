import {zipTool} from "./package-zip.mjs";
import {readFileSync, mkdtempSync, writeFileSync, mkdirSync, existsSync} from "node:fs";
import {execFileSync} from "node:child_process";
import assert from "node:assert/strict";
import {tmpdir} from "node:os";
import {join} from "node:path";
import test from "node:test";
const dir=mkdtempSync(join(tmpdir(),"test-pack-"));
mkdirSync(join(dir,"input's"));
const args={source_dir:"input's",output_zip:"out/archive.zip",filenames:["x.json","a file.md"]};
const code=readFileSync("package_guard.py","utf8");
test("two files, quote and space in arguments, do not run file content",async()=>{
  writeFileSync(join(dir,args.source_dir,"x.json"),'{"a":1}');
  writeFileSync(join(dir,args.source_dir,"a file.md"),"Actual measurement 2");
  const tool=zipTool(async(cmd)=>({exit_code:0,output:execFileSync("/bin/sh",["-c",cmd],{encoding:"utf8"})}),code,dir);
  const answer=await tool.execute("id",args);
  assert.deepEqual(answer.details.sizes,{"x.json":7,"a file.md":20});
  assert.ok(existsSync(join(dir,args.output_zip)));
  assert.ok(answer.content[0].text.includes("Actual measurement 2"));
});
test("reject incomplete, invalid, truncated and failed responses",async()=>{
  for(const r of [{output:"{}",exit_code:0},{output:"",exit_code:1},{output:"xx",exit_code:0},{timed_out:true},{truncated:true}]){
    await assert.rejects(zipTool(async()=>r,code,dir).execute("id",args));
  }
});
test("invalid inventory never dispatched",async()=>{
  let count=0;
  for(const filenames of [[],["../x"],["a/b"],["\\path"],[null]]){
    await assert.rejects(zipTool(async()=>{count++},code,dir).execute("id",{...args,filenames}));
  }
  assert.equal(count,0);
});

test("unexpected or false previews never reach the model",async()=>{
  const sizes={"x.json":7,"a file.md":20};
  for(const readback of [{"extra.md":"another"},{"x.json":"short"},{"a file.md":42},[],null]){
    await assert.rejects(zipTool(async()=>({exit_code:0,output:JSON.stringify({sizes,readback})}),code,dir).execute("id",args));
  }
});
