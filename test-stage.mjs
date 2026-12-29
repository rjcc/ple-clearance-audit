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
