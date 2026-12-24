// SPDX-License-Identifier: Apache-2.0
// Experimental Pi calculation tool. No file, network or process access.
const INVALID = "Invalid input: use 1-32 pairs of decimal strings and a decimal multiplier.";
const DECIMAL = /^-?[0-9]{1,10}(?:\.[0-9]{1,8})?$/;
const SCALE = 100000000n;
const UNITS_PER_CENT = SCALE ** 3n / 100n;

function scaled(text) {
  if (typeof text !== "string" || text.length > 20 || !DECIMAL.test(text)) return null;
  const [whole, fraction = ""] = text.split(".");
  return BigInt(whole + fraction.padEnd(8, "0"));
}

// Each input has eight decimal places internally. Keep all 24 places
// through the multiplication, then round the magnitude to cents once.
export function sum_products(pairs, multiplier) {
  if (typeof pairs !== "string" || pairs.length > 4096) return INVALID;
  const factor = scaled(multiplier);
  if (factor === null) return INVALID;
  let rows;
  try {
    rows = JSON.parse(pairs);
  } catch {
    return INVALID;
  }
  if (!Array.isArray(rows) || rows.length < 1 || rows.length > 32) return INVALID;
  let total = 0n;
  for (const pair of rows) {
    if (!Array.isArray(pair) || pair.length !== 2) return INVALID;
    const quantity = scaled(pair[0]), rate = scaled(pair[1]);
    if (quantity === null || rate === null) return INVALID;
    total += quantity * rate;
  }
  const amount = total * factor;
  const absolute = amount < 0n ? -amount : amount;
  const cents = (absolute + UNITS_PER_CENT / 2n) / UNITS_PER_CENT;
  const sign = amount < 0n && cents !== 0n ? "-" : "";
  return sign + (cents / 100n).toString() + "." + (cents % 100n).toString().padStart(2, "0");
}

export const sumProductsTool = {
  name: "sum_products",
  label: "Sum products (experimental)",
  description: 'Multiply each pair, sum, apply multiplier and round half up once to two decimals. Pass pairs as JSON, e.g. [["3.2","4.5"],["-1","2"]], and multiplier as decimal text.',
  parameters: {
    type: "object",
    properties: {pairs: {type: "string"}, multiplier: {type: "string"}},
    required: ["pairs", "multiplier"],
    additionalProperties: false
  },
  async execute(_id, input) {
    const text = sum_products(input?.pairs, input?.multiplier);
    return {content: [{type: "text", text}], details: {}};
  }
};
