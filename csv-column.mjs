// SPDX-License-Identifier: Apache-2.0
// Only the task container opens the source file. User fields go to stdin as data.
const source = String.raw`import csv, io, json, pathlib, re, sys
from decimal import Decimal, Inexact, Rounded, localcontext

def checked(condition, message):
    if not condition:
        sys.exit(message)

args = json.load(sys.stdin)
path = pathlib.Path(args["path"])
key = args["column"]
cap = 10 * 1024 * 1024
checked(path.is_file() and path.stat().st_size <= cap, "Expected a regular CSV up to 10 MiB.")
with path.open("rb") as f:
    buf = f.read(cap + 1)
checked(len(buf) <= cap and b"\0" not in buf, "Invalid CSV or size.")
reader = csv.reader(io.StringIO(buf.decode("utf-8-sig"), newline=""), strict=True)
header = next((row for row in reader if row and not row[0].lstrip().startswith("#")), [])
checked(header and all(s.strip() for s in header), "Missing CSV header.")
checked(len(header) == len(set(header)), "Duplicate CSV headers.")
checked(key in header, "Read the header and supply an exact column name.")
index = header.index(key)
rows = 0
negative = 0
with localcontext() as ctx:
    ctx.prec = 100
    ctx.traps[Inexact] = ctx.traps[Rounded] = True
    total = Decimal(0)
    for row in reader:
        checked(len(row) == len(header), f"Malformed CSV record {rows+1}.")
        s = row[index].strip()
        checked(len(s) <= 64 and re.fullmatch(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?", s),
                f"Missing or invalid number in record {rows+1}.")
        value = Decimal(s)
        checked(-40 <= value.as_tuple().exponent <= 40 and value.adjusted() <= 40, "Number outside supported scale.")
        total += value
        rows += 1
        negative += int(value < 0)
        checked(rows <= 250000, "Too many rows.")
checked(rows, "No data rows.")
print(json.dumps(dict(column=key, rows=rows, negative_rows=negative, sum=format(total, "f"))))
`;
function quote(s) {
  if (typeof s!=="string" || !s.trim() || s.length>8192 || s.includes("\0")) throw new Error("Invalid argument.");
  return "'" + s.replaceAll("'", "'\\''") + "'";
}
export function columnTool(run, cwd) {
  return {
    name:"sum_column", label:"Sum a signed CSV column",
    description:"Read every data row in a comma-separated UTF-8 CSV. Supply the path and exact numeric column header. Returns the row count and exact signed decimal sum, including all negative rows. No filtering. Rejects missing or malformed values.",
    parameters:{type:"object",required:["path","column"],properties:{
      path:{type:"string"},column:{type:"string"}
    },additionalProperties:false},
    async execute(id, args, signal) {
      if (signal?.aborted) throw new Error("aborted");
      const {path,column}=args || {};
      if (typeof path!=="string" || !/\.csv$/i.test(path) || typeof column!=="string" ||
          !column.trim() || path.includes("\0") || column.includes("\0")) throw new Error("Expected CSV path and numeric column name.");
      const command="cd "+quote(cwd)+" || exit 1\nprintf '%s' "+quote(JSON.stringify({path,column}))+" | python3 -I -c "+quote(source);
      const r=await run(command);
      if (r.timed_out || r.truncated || r.exit_code!==0) throw new Error("Sum unavailable. "+String(r.output || "").slice(-210));
      const data=JSON.parse(r.output);
      if (data.column!==column || !Number.isSafeInteger(data.rows) || data.rows<1 ||
          !Number.isSafeInteger(data.negative_rows) || data.negative_rows<0 || data.negative_rows>data.rows ||
          typeof data.sum!=="string" || !/^-?\d+(\.\d+)?$/.test(data.sum)) throw new Error("Invalid sum receipt.");
      return {content:[{type:"text",text:"Data rows = "+data.rows+". Signed sum = "+data.sum+". This includes "+data.negative_rows+" negative rows. Use these exact values for a whole-column total."}],details:data};
    }
  };
}
