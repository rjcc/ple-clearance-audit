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

// Canonical decimal text for an exact intermediate result. Never pass
// through floating point, including when a value is smaller than one cent.
function decimalText(value, places) {
  if (value === 0n) return "0";
  const digits = (value < 0n ? -value : value).toString().padStart(places + 1, "0");
  const fraction = digits.slice(-places).replace(/0+$/, "");
  return (value < 0n ? "-" : "") + digits.slice(0, -places) + (fraction ? "." + fraction : "");
}

// Each input has eight decimal places internally. Keep all 24 places
// through the multiplication, then round the magnitude to cents once.
function calculate(pairs, multiplier, includeReceipt) {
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
  let subtotal = 0n;
  const products = includeReceipt ? [] : null;
  for (const pair of rows) {
    if (!Array.isArray(pair) || pair.length !== 2) return INVALID;
    const quantity = scaled(pair[0]), rate = scaled(pair[1]);
    if (quantity === null || rate === null) return INVALID;
    const product = quantity * rate;
    subtotal += product;
    if (products) products.push(decimalText(product, 16));
  }
  const amount = subtotal * factor;
  const absolute = amount < 0n ? -amount : amount;
  const cents = (absolute + UNITS_PER_CENT / 2n) / UNITS_PER_CENT;
  const sign = amount < 0n && cents !== 0n ? "-" : "";
  const total = sign + (cents / 100n).toString() + "." + (cents % 100n).toString().padStart(2, "0");
  if (!includeReceipt) return total;
  return JSON.stringify({
    products,
    subtotal: decimalText(subtotal, 16),
    unrounded: decimalText(amount, 24),
    total
  });
}

export function sum_products(pairs, multiplier) {
  return calculate(pairs, multiplier, false);
}

// Experimental opt-in response with exact intermediate values.
export function sum_products_receipt(pairs, multiplier) {
  return calculate(pairs, multiplier, true);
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

// Register this in place of sumProductsTool, never alongside it.
export const receiptTool = {
  ...sumProductsTool,
  description: sumProductsTool.description +
    " Returns exact products, subtotal, unrounded amount and final two-decimal total as JSON.",
  async execute(_id, input) {
    const text = sum_products_receipt(input?.pairs, input?.multiplier);
    return {content: [{type: "text", text}], details: {}};
  }
};
