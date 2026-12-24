// SPDX-License-Identifier: Apache-2.0
// Offline tests of the experimental Pi calculation tool.
import {test} from "node:test";
import assert from "node:assert/strict";
import {sum_products, sumProductsTool} from "./sum-products.mjs";

const INVALID = "Invalid input: use 1-32 pairs of decimal strings and a decimal multiplier.";
const one = '[["1","1"]]';
const calculate = (rows, multiplier = "1") => sum_products(JSON.stringify(rows), multiplier);

test("multiply, combine credits and apply a decimal multiplier", () => {
  assert.equal(calculate([["3.2","4.5"],["-1","2"]], "1.125"), "13.95");
  assert.equal(calculate([["38.765","112.35"]]), "4355.25");
  assert.equal(calculate([["00003","0002.2500"]], "-1.2"), "-8.10");
});

test("defer rounding until after the sum and multiplier", () => {
  assert.equal(calculate([["1","0.004"],["1","0.004"]]), "0.01");
  assert.equal(calculate([["1","0.005"],["1","0.005"]]), "0.01");
  assert.equal(calculate([["1","0.005"]], "0.5"), "0.00");
  assert.equal(calculate([["1","0.005"]], "3"), "0.02");
});

test("round ties away from zero and handle fractional carries", () => {
  for (const [input, expected] of [
    ["1.005","1.01"], ["-1.005","-1.01"], ["-0.005","-0.01"],
    ["9.995","10.00"], ["-9.995","-10.00"], ["0.00499999","0.00"]
  ]) assert.equal(sum_products(one, input), expected);
  assert.equal(calculate([["0.1","0.1"]], "0.49999999"), "0.00");
  assert.equal(calculate([["-0.1","0.1"]], "0.50000000"), "-0.01");
});

test("canonical zero even for cancellation and negative sub-cent totals", () => {
  assert.equal(sum_products(one, "-0.00000000"), "0.00");
  assert.equal(calculate([["-2","3"],["1","6"]], "-100"), "0.00");
  assert.equal(calculate([["-0.00499999","1"]]), "0.00");
});

test("retain precision at maximum widths and after near cancellation", () => {
  const high = "9999999999.99999999";
  assert.equal(calculate(Array(32).fill([high, high]), high), "31999999999999999904000000000000.00");
  assert.equal(calculate([[high,high],["-9999999999.99999998",high]], high), "1000000000000.00");
  assert.equal(calculate([["-"+high,"0.00000001"]]), "-100.00");
});

test("bound the serialized length and number of rows", () => {
  assert.equal(sum_products(one.padEnd(4096), "1"), "1.00");
  assert.equal(sum_products(one.padEnd(4097), "1"), INVALID);
  assert.equal(calculate(Array(33).fill(["1","1"])), INVALID);
  assert.equal(calculate([]), INVALID);
});

test("reject malformed JSON, unquoted amounts, nested records and missing values", () => {
  for (const input of [null,undefined,42,{},[["1","2"]],"","{","false","null","{}",
    '[["1","2"],]', '[["1"]]', '[["1","1","1"]]', '[null]', '["12"]',
    '[[1,2]]', '[["2",["1"]]]', '[["1","2"],["3",null]]']) {
    assert.equal(sum_products(input, "1"), INVALID);
  }
  assert.equal(sum_products(one), INVALID);
});

test("apply the strict decimal grammar to all three operands", () => {
  for (const value of [null,1,true,{},["1"],"", "1\n","1\r","1\r\n","1\u2028"," 1","1 ",
      "+1",".5","-.2","2.","-","1e4","0xff","1,000","Infinity","NaN","1+2",
      "12345678901","1.123456789","-00000000000.00000000"]) {
    assert.equal(calculate([[value,"1"]]), INVALID);
    assert.equal(calculate([["1",value]]), INVALID);
    assert.equal(sum_products(one, value), INVALID);
  }
});

test("Pi tool schema and result expose only the requested text", async () => {
  assert.equal(sumProductsTool.name, "sum_products");
  assert.deepEqual(sumProductsTool.parameters.required, ["pairs","multiplier"]);
  for (const field of sumProductsTool.parameters.required) {
    assert.equal(sumProductsTool.parameters.properties[field].type, "string");
  }
  for (const [input, expected] of [[{pairs:one, multiplier:"-0.005"},"-0.01"], [{},INVALID]]) {
    assert.deepEqual(await sumProductsTool.execute("test", input),
      {content:[{type:"text", text:expected}], details:{}});
  }
});
