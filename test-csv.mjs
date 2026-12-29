import test from "node:test";
import assert from "node:assert/strict";
import {columnTool} from "./csv-column.mjs";
import {mkdtempSync,writeFileSync} from "node:fs";
import {spawnSync} from "node:child_process";
import {tmpdir} from "node:os";
import {join} from "node:path";
const dir=mkdtempSync(join(tmpdir(),"sum owner's-"));
const tool=columnTool(async cmd=>{
  const p=spawnSync("/bin/sh",["-c",cmd],{encoding:"utf8"});
  return {exit_code:p.status,output:p.stdout+p.stderr};
},dir);
const calculate=(data,column="Q",path="a.csv")=>{
  writeFileSync(join(dir,path),data);
  return tool.execute("id",{path,column});
};
test("exact signed sum with BOM, embedded commas, apostrophes and reversals",async()=>{
  let r=await calculate("\ufeffname,Q\r\n\"a,b\",12.5\r\nsecond,-14.09\r\nthird,0\r\nlast,.09\r\n","Q","Sam's file.csv");
  assert.deepEqual(r.details,{column:"Q",sum:"-1.50",negative_rows:1,rows:4});
});
test("preserve low-order digits and parse scientific notation",async()=>{
  const r=await calculate("Q\n1000000000000000000000000\n1e-12\n-1000000000000000000000000\n");
  assert.equal(r.details.sum,"0.000000000001");
});
test("reject malformed records and ambiguous or absent keys",async()=>{
  for(const bad of ["Q,Q\n1,2\n","P\n1\n","Q\n","P,Q\nx,\n","Q\n1,2\n","Q\n\n3\n","Q\n\"1\n"])
    await assert.rejects(calculate(bad),/Sum unavailable/);
});
test("no mixed units, NaN, exponent overflow or silent truncation",async()=>{
  for(const bad of ["1 kg","1_000","Infinity","NaN","1e100","1e-41","1.2.3"])
    await assert.rejects(calculate("Q\n10\n"+bad+"\n"),/Sum unavailable/);
});
test("headers and filenames stay literal across shell boundary",async()=>{
  assert.equal((await calculate("O'Brien\n23\n","O'Brien","cost $(false).csv")).details.sum,"23");
});
test("reject forged or partial responses",async()=>{
  for(const r of [{truncated:true},{exit_code:1},{timed_out:true},{exit_code:0,output:"{}"},
    {exit_code:0,output:JSON.stringify({rows:1,column:"Q",negative_rows:2,sum:"4"})}])
    await assert.rejects(columnTool(async()=>r,dir).execute("id",{path:"a.csv",column:"Q"}));
});
test("cancel and reject invalid inputs before dispatch",async()=>{
  let calls=0;
  const t=columnTool(async()=>{calls++},dir);
  await assert.rejects(t.execute("id",{path:"a.csv",column:"Q"},{aborted:true}),/aborted/);
  for(const args of [{path:"text.txt",column:"q"},{path:"a.csv",column:null},{path:"a.csv",column:"\0"}])await assert.rejects(t.execute("id",args));
  assert.equal(calls,0);
});
