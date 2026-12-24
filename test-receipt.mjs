// SPDX-License-Identifier: Apache-2.0
// Offline tests of the opt-in experimental calculator receipt.
import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import * as modules from "node:module";
import {sum_products, sum_products_receipt, sumProductsTool, receiptTool} from "./sum-products.mjs";

const invalid = "Invalid input: use 1-32 pairs of decimal strings and a decimal multiplier.";
const one = '[["1","1"]]';
const receipt = (rows, multiplier="1") => JSON.parse(sum_products_receipt(JSON.stringify(rows), multiplier));

test("ordered exact products, credits and retained source precision", () => {
  const rows = '[["0003.2000","4.50"],["-1","2.0000"],["-0.00","0.10"]]';
  assert.equal(sum_products_receipt(rows, "-1.1250"),
    '{"products":["14.4","-2","0"],"subtotal":"12.4","unrounded":"-13.95","total":"-13.95"}');
  assert.equal(sum_products(rows, "-1.1250"), "-13.95");
  assert.deepEqual(receipt([["38.765","112.35"]]), {
    products:["4355.24775"], subtotal:"4355.24775", unrounded:"4355.24775", total:"4355.25"
  });
});

test("round signed ties only once and leave the exact pre-round result intact", () => {
  for (const [factor,unrounded,total] of [["0.5","0.005","0.01"],["-0.5","-0.005","-0.01"],
      ["-0.49999999","-0.0049999999","0.00"],["999.5","9.995","10.00"]]) {
    assert.deepEqual(receipt([["1","0.005"],["1","0.005"]], factor),
      {products:["0.005","0.005"],subtotal:"0.01",unrounded,total});
  }
});

test("zeroes and negative zero use canonical decimal text", () => {
  assert.deepEqual(receipt([["2","3"],["-2","3"]],"-100"),
    {products:["6","-6"],subtotal:"0",unrounded:"0",total:"0.00"});
  assert.deepEqual(receipt([["-1","-1"]],"-0.00000000"),
    {products:["1"],subtotal:"1",unrounded:"0",total:"0.00"});
});

test("preserve all 16 and 24 fractional digits and the maximum 32 products", () => {
  const tiny = "0.00000001", high = "9999999999.99999999";
  assert.deepEqual(receipt([[tiny,tiny]], "-"+tiny), {
    products:["0.0000000000000001"], subtotal:"0.0000000000000001",
    unrounded:"-0.000000000000000000000001",total:"0.00"
  });
  assert.deepEqual(receipt(Array(32).fill([high,high]), high), {
    products:Array(32).fill("99999999999999999800.0000000000000001"),
    subtotal:"3199999999999999993600.0000000000000032",
    unrounded:"31999999999999999904000000000000.000095999999999999999968",
    total:"31999999999999999904000000000000.00"
  });
});

test("reject invalid input identically without emitting partial data", () => {
  assert.equal(sum_products_receipt(one.padEnd(4096),"1"),sum_products_receipt(one,"1"));
  for (const bad of [one.padEnd(4097), JSON.stringify(Array(33).fill(["1","2"])),
      "[]",null,undefined,"",{},[["1","2"]],"[", '[["3","2"],["1","2."]]',
      '[["1","2"],[]]', '[[1,"2"]]', '[["1",{}]]']) {
    assert.equal(sum_products_receipt(bad,"1"),invalid);
    assert.equal(sum_products(bad,"1"),invalid);
  }
  for (const bad of ["1\n","1\r\n","1\u2028","+1","-.1","1e3","12345678901","0.000000001",null,1]) {
    assert.equal(sum_products_receipt(one,bad),invalid);
    assert.equal(sum_products_receipt(JSON.stringify([["1",bad]]),"1"),invalid);
    assert.equal(sum_products_receipt(JSON.stringify([[bad,"1"]]),"1"),invalid);
  }
});

test("Pi descriptor changes only the description suffix and returned text", async () => {
  for (const key of ["name","label","parameters"]) assert.deepEqual(receiptTool[key],sumProductsTool[key]);
  assert.equal(receiptTool.description, sumProductsTool.description +
    " Returns exact products, subtotal, unrounded amount and final two-decimal total as JSON.");
  const input = {pairs:one,multiplier:"1.005"};
  assert.deepEqual(await receiptTool.execute("trial",input), {
    content:[{type:"text",text:sum_products_receipt(one,"1.005")}],details:{}
  });
  assert.equal((await sumProductsTool.execute("trial",input)).content[0].text,"1.01");
  assert.deepEqual(await receiptTool.execute("trial",{}),{content:[{type:"text",text:invalid}],details:{}});
});

test("opt-in extension registers only the receipt variant", async () => {
  const path = new URL("./task-tools.ts", import.meta.url);
  const source = readFileSync(path, "utf8");
  assert.match(source,/import\s*\{\s*receiptTool\s*\}\s*from ['"]\.\/sum-products\.mjs['"]/);
  assert.equal(source.match(/register\(receiptTool\)/g)?.length,1);
  assert.doesNotMatch(source,/register\(sumProductsTool\)/);
  // Exercise the actual extension entry point where Node supports TS and
  // synchronous module hooks. Only Pi's package is stubbed, never the calculator.
  if (!modules.registerHooks || !process.features.typescript) return;
  const definitions = ["Bash","Read","Write","Edit"].map(tool =>
    "export const create"+tool+"ToolDefinition=()=>({name:'"+tool.toLowerCase()+"'});").join("\n");
  const hooks = modules.registerHooks({
    resolve(specifier, context, next) {
      if (specifier === "@earendil-works/pi-coding-agent") {
        return {shortCircuit:true,url:"data:text/javascript,"+encodeURIComponent(definitions)};
      }
      return next(specifier,context);
    }
  });
  try {
    const {default:register} = await import(path.href);
    const tools = [];
    register({registerTool:tool=>tools.push(tool),on:()=>{},getAllTools:()=>tools});
    const calculators = tools.filter(tool=>tool.name==="sum_products");
    assert.equal(calculators.length,1);
    const result = await calculators[0].execute("trial",{pairs:one,multiplier:"1.005"});
    assert.equal(result.content[0].text,sum_products_receipt(one,"1.005"));
  } finally {
    hooks.deregister();
  }
});
