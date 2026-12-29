import assert from "node:assert/strict";
import test from "node:test";
import {deliveryTools} from "./stage.mjs";
const target="/lab/out/all.zip";
const names=["input.xlsx","note.md"];
function fake(name,log,success=true){
  return {name,async execute(id,args){log.push(args);return{isError:!success,content:[]}}};
}
test("root-level deliverables go beside the requested archive, preserving input paths",async()=>{
  const w=deliveryTools("/lab",target,names), log=[];
  const args={template:"original.xlsx",output:"input.xlsx"};
  const res=await w(fake("workbook",log)).execute("1",args);
  assert.equal(args.output,"input.xlsx");
  assert.deepEqual(log[0],{template:"original.xlsx",output:"/lab/out/input.xlsx"});
  assert.match(res.content[0].text,/note.md/);
  await w(fake("read",log)).execute("2",{path:"input.xlsx"});
  assert.equal(log[1].path,"/lab/out/input.xlsx");
  const final=await w(fake("write",log)).execute("3",{path:"/lab/note.md"});
  assert.match(final.content[0].text,/package_zip/);
  await w(fake("package_zip",log)).execute("4",{filenames:names,source_dir:".",output_zip:"all.zip"});
  assert.deepEqual(log[3],{filenames:names,source_dir:"/lab/out",output_zip:target});
});
test("do not move unrelated work or treat errors as confirmed",async()=>{
  const w=deliveryTools("/lab",target,names), log=[];
  await w(fake("workbook",log,false)).execute("1",{output:"input.xlsx"});
  await w(fake("read",log)).execute("2",{path:"input.xlsx"});
  assert.equal(log[1].path,"input.xlsx");
  await w(fake("write",log)).execute("3",{path:"draft/note.md"});
  assert.equal(log[2].path,"draft/note.md");
  await assert.rejects(w(fake("package_zip",log)).execute("4",{filenames:["note.md"]}));
  assert.equal(log.length,3);
});
test("no archive overrides without a complete declaration",()=>{
  const f=fake("write",[]);
  assert.equal(deliveryTools("/lab",target,[])(f),f);
  assert.equal(deliveryTools("/lab","",names)(f),f);
});

test("auto-package only after every correct write, once and without a final model turn",async()=>{
  const log=[];
  const w=deliveryTools("/lab",target,names,fake("auto",log));
  await w(fake("workbook",log)).execute("x",{output:"input.xlsx"});
  await w(fake("write",log,false)).execute("y",{path:"note.md"});
  assert.equal(log.length,2);
  const receipt=await w(fake("write",log)).execute("z",{path:"note.md"});
  assert.equal(log.length,4);
  assert.deepEqual(log.at(-1),{source_dir:"/lab/out",output_zip:target,filenames:names});
  assert.match(receipt.content.at(-1).text,/saved and reopened/);
  await w(fake("write",log)).execute("y",{path:"note.md"});
  assert.equal(log.length,5);
});
test("do not claim success on failed pack and never package on cancellation",async()=>{
  for (const aborted of [true,false]){
    let attempts=0;
    const w=deliveryTools("/lab",target,["x.txt"],{async execute(){attempts++; throw new Error("incomplete")}});
    const res=await w(fake("write",[])).execute("x",{path:"x.txt"},{aborted});
    assert.equal(attempts,aborted?0:1);
    assert.doesNotMatch(res.content.at(-1).text,/saved and reopened/);
    if(!aborted)assert.match(res.content.at(-1).text,/not confirmed/);
  }
});
import {zipTool} from "./package-zip.mjs";
import {readFileSync,writeFileSync,mkdirSync,mkdtempSync,existsSync} from "node:fs";
import {execFileSync} from "node:child_process";
import {tmpdir} from "node:os";
import {join} from "node:path";
test("verified first archive survives subsequent writes and a second automatic pack", {skip:process.platform==="win32"}, async()=>{
  const root=mkdtempSync(join(tmpdir(),"first-pack-"));
  const dst=join(root,"out","complete.zip");
  mkdirSync(join(root,"out"));
  const tool=zipTool(async cmd=>({exit_code:0,output:execFileSync("/bin/sh",["-c",cmd],{encoding:"utf8",stdio:["ignore","pipe","pipe"]})}),readFileSync("package_guard.py","utf8"),root,dst,true);
  const w=deliveryTools(root,dst,["x.txt","z.json"],tool);
  const write=w({name:"write",async execute(id,args){writeFileSync(args.path,args.content);return {content:[]}}});
  await write.execute("1",{path:"x.txt",content:"Total 22"});
  assert.ok(!existsSync(dst));
  const res=await write.execute("2",{path:"z.json",content:'{"total":22}'});
  assert.ok(res.content.some(x=>x.text.includes("saved and reopened")));
  const original=readFileSync(dst);
  assert.ok(original.length>100);
  writeFileSync(join(root,"out","x.txt"),"Changed");
  await assert.rejects(tool.execute("id",{source_dir:"out",output_zip:dst,filenames:["x.txt","z.json"]}));
  assert.deepEqual(readFileSync(dst),original);
});
