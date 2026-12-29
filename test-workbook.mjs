import {textWrites,bookTool} from "./workbook-tool.mjs";
import {zipTool} from "./package-zip.mjs";
import assert from "node:assert/strict";
import test from "node:test";
import {readFileSync,mkdtempSync,existsSync} from "node:fs";
import {execFileSync} from "node:child_process";
import {tmpdir} from "node:os";
import {join} from "node:path";
test("prevent binary names from reaching text writer",async()=>{
  const saved=[];
  const writer=textWrites(async p=>saved.push(p));
  for(const p of ["a.XLSX","test.zip"])await assert.rejects(writer(p,"text"));
  await writer("out/a.md","text");
  assert.deepEqual(saved,["out/a.md"]);
});
test("incorrect final ZIP rejected before dispatch", async ()=>{
  let count=0;
  await assert.rejects(zipTool(async()=>{count++},"x","/lab","/lab/out/x.zip").execute("id",{source_dir:"out",output_zip:"x.zip",filenames:["a.txt"]}),/requested/);
  assert.equal(count,0);
});
test("reject failed or truncated workbook results",async()=>{
  for(const r of [{exit_code:0,output:"{}"},{exit_code:1},{truncated:true},{timed_out:true}]){
    await assert.rejects(bookTool(async()=>r,"s","/lab").execute("id",{template:"a.xlsx"}));
  }
});
test("real template to ZIP across the shell boundary",{skip:process.platform==="win32"},async()=>{
  const dir=mkdtempSync(join(tmpdir(),"test-book-"));
  const call=async cmd=>({exit_code:0,output:execFileSync("/bin/sh",["-c",cmd],{encoding:"utf8"})});
  execFileSync("python3",["-I","-c","from openpyxl import Workbook; w=Workbook();w.active.append(['Line','Value']);w.save('template.xlsx')"],{cwd:dir});
  const tool=bookTool(call,readFileSync("workbook.py","utf8"),dir);
  let res=await tool.execute("id",{template:"template.xlsx"});
  assert.match(res.content[0].text,/Line/);
  const req={template:"template.xlsx",output:"out/result.xlsx",start_row:2,rows:[["O'Brien",12],["=literal",0]]};
  res=await tool.execute("id",req);
  assert.match(res.content[0].text,/"verified":4/);
  const dest=join(dir,"out","report.zip");
  const zip=zipTool(call,readFileSync("package_guard.py","utf8"),dir,dest);
  const answer=await zip.execute("id",{source_dir:"out",output_zip:"out/report.zip",filenames:["result.xlsx"]});
  assert.ok(existsSync(dest));
  assert.ok(answer.details.sizes["result.xlsx"]>1000);
});

test("cell edits reject ambiguous row blocks before calling the relay", async()=>{
  let calls=0;
  const t=bookTool(async()=>{calls++},"x","/app");
  const arg={template:"example.xlsx",output:"copy.xlsx",cells:[{address:"E7",value:8}]};
  for (const more of [{cells:[]},{start_row:2},{start_column:1},{rows:[["a"]]},{output:""}])
    await assert.rejects(t.execute("id",{...arg,...more}));
  assert.equal(calls,0);
});
test("named cells through relay retain numeric and literal types",async()=>{
  const cwd=mkdtempSync(join(tmpdir(),"named-cells-"));
  execFileSync("python3",["-I","-c","from openpyxl import Workbook; Workbook().save('src.xlsx')"],{cwd});
  const t=bookTool(async cmd=>({exit_code:0,output:execFileSync("/bin/sh",["-c",cmd],{encoding:"utf8"})}),readFileSync("workbook.py","utf8"),cwd);
  const receipt=await t.execute("item",{template:"src.xlsx",output:"copy.xlsx",cells:[{address:"D6",value:"Owner's cost"},{address:"E6",value:-42}]});
  assert.match(receipt.content[0].text,/"E6":-42/);
  assert.match(receipt.content[0].text,/Owner's cost/);
});
