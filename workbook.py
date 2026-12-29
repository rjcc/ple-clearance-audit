"""Read one JSON object from stdin. Requires openpyxl.

Inspect: {"template":"input.xlsx","sheet":"Data"}
Write: add "output":"new.xlsx","start_row":2,"start_column":1,"rows":[["ID",null,3]].
For sparse edits use "cells":[{"address":"F7","value":9}] in place of a row block.
The active sheet and column 1 are defaults. Null skips cells. Strings are literal.
Supply all edits on each write. A fresh template copy replaces the previous output
only after readback. Use a separate destination. This does not recalculate formulas.
"""
import json
import math
import os
import re
from pathlib import Path
import sys
import tempfile
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter, column_index_from_string


def check(ok, message):
    if not ok:
        raise ValueError(message)


def positions(req, rows):
    if "cells" in req:
        check(not {"rows", "start_row", "start_column"}.intersection(req),
              "choose named cells or a row block, not both")
        cells = req["cells"]
        check(isinstance(cells, list) and 0 < len(cells) <= 10000, "invalid cells")
        for item in cells:
            check(isinstance(item, dict) and set(item) == {"address", "value"},
                  "supply address and value for each cell")
            addr = item["address"]
            match = isinstance(addr, str) and re.fullmatch(r"([A-Za-z]{1,3})([1-9][0-9]{0,6})", addr)
            check(match, "expected one A1 cell reference, without a sheet or range")
            row = int(match[2])
            column = column_index_from_string(match[1].upper())
            check(row <= 1048576 and column <= 16384, "cell outside Excel limits")
            yield row, column, item["value"]
        return
    r, c = req.get("start_row"), req.get("start_column", 1)
    check(type(r) is int and 1 <= r <= 1048576 and type(c) is int and 1 <= c <= 16384,
          "need positive Excel coordinates")
    check(isinstance(rows, list) and rows and r+len(rows)-1 <= 1048576, "invalid rows")
    for i, row in enumerate(rows, r):
        check(isinstance(row, list) and row and c+len(row)-1 <= 16384, "invalid row")
        for j, val in enumerate(row, c):
            if val is None:
                continue
            yield i, j, val


def run(req):
    source = Path(req["template"])
    check(source.suffix.lower() == ".xlsx" and source.is_file(), "need existing xlsx")
    rows, dest = req.get("rows", []), req.get("output")
    book = load_workbook(source)
    title = req.get("sheet")
    check(title is None or isinstance(title, str), "sheet must be a name")
    by_name = {s.casefold():s for s in book.sheetnames}
    if title and title.casefold() in by_name:
        sheet = book[by_name[title.casefold()]]
    elif not title or title.strip().casefold() in ("", "active", "active sheet"):
        sheet = book.active
    else:
        raise ValueError(f"Unknown sheet. Choose from {book.sheetnames[:12]} or omit sheet for the active worksheet.")
    check(sheet in book.worksheets, "choose a worksheet")
    if dest in (None, ""):
        check(rows == [] and "cells" not in req, "output required for edits")
        preview = [{get_column_letter(c.column): str(c.value)[:48] for c in row
                    if c.value is not None} for row in sheet.iter_rows(max_row=4, max_col=20)]
        return dict(sheets=book.sheetnames[:24], count=len(book.sheetnames),
                    sheet=sheet.title, headers=preview)
    out = Path(dest)
    check(out.suffix.lower() == ".xlsx" and not out.is_symlink(), "need xlsx destination")
    check(not out.exists() or not source.samefile(out), "cannot overwrite template")
    edits = {}
    for i, j, val in positions(req, rows):
        check(type(val) in (str, bool, int, float), "need JSON scalars")
        if isinstance(val, str):
            check(val.strip() and len(val) <= 32767, "use null to skip blank text")
        if isinstance(val, float):
            check(math.isfinite(val), "nonfinite number")
        cell = sheet.cell(i, j)
        check(cell.coordinate not in edits, f"duplicate edit at {cell.coordinate}")
        check(cell.data_type != "f", f"protected formula {cell.coordinate}")
        cell.value = val
        if isinstance(val, str):
            cell.data_type = "s"
        edits[cell.coordinate] = val
    check(edits, "no changes supplied")
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=out.parent, suffix=".xlsx")
    os.close(fd)
    try:
        book.save(name)
        verify = load_workbook(name)
        check(verify.sheetnames == book.sheetnames, "sheet list changed")
        saved = verify[sheet.title]
        for addr, expected in edits.items():
            cell = saved[addr]
            check(cell.value == expected and cell.data_type != "f"
                  and (not isinstance(expected, str) or cell.data_type == "s"),
                  f"readback failed at {addr}")
        sample = {addr: saved[addr].value for addr in list(edits)[:8]
                  if len(str(saved[addr].value)) <= 90}
        verify.close()
        os.replace(name, out)
    finally:
        Path(name).unlink(missing_ok=True)
    return dict(sheet=sheet.title, verified=len(edits), bytes=out.stat().st_size,
                sample=sample, first=next(iter(edits)), last=next(reversed(edits)))


if __name__ == "__main__":
    try:
        request = sys.stdin.buffer.read(2000001)
        check(len(request) <= 2000000, "request exceeds 2 MB")
        print(json.dumps(run(json.loads(request)), ensure_ascii=False))
    except Exception as error:
        print(json.dumps({"error": str(error)[:240]}))
        sys.exit(1)
