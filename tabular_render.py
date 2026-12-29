"""Render a single, fully specified table and its companion files into a new ZIP."""
import json
import math
import os
from pathlib import Path
import re
import stat
import tempfile
from zipfile import ZipFile

if "package" not in globals():
    from package_guard import key, leaf, package, require


def _report_text(value, limit=32767):
    require(type(value) is str and value.strip() and len(value) <= limit
            and value.isprintable() and not value.lstrip().startswith("="),
            "Expected nonempty, single-line text without formulas")
    return value


def _report_number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _report_path(path):
    require(path.is_absolute() and ".." not in path.parts and str(path).isprintable()
            and not path.anchor.startswith("\\\\")
            and not any(p.is_symlink() or getattr(p, "is_junction", lambda: False)()
                        for p in (path, *path.parents))
            and path.resolve() == path, "Expected an absolute path without traversal or links")


def _report_sheet(book, headers, rows):
    # Inspect stored cells only. Styled empty cells can extend to the last Excel row.
    matches = []
    for sheet in book.worksheets:
        first = {c.column: c.value for c in sheet._cells.values()
                 if c.row == 1 and c.value is not None}
        if first == dict(enumerate(headers, 1)):
            matches.append(sheet)
    require(len(matches) == 1, "Expected one sheet with exact first-row headers")
    sheet = matches[0]
    require(not sheet.merged_cells.ranges, "Merged cells in the report table")
    data = {(c.row, c.column): c for c in sheet._cells.values()
            if c.row > 1 and c.value is not None}
    require(len(data) == len(rows) * len(headers), "Existing or missing report data")
    for r, row in enumerate(rows, 2):
        for col, value in enumerate(row, 1):
            cell = data.get((r, col))
            kind = "s" if type(value) is str else "b" if type(value) is bool else "n"
            require(cell is not None and cell.data_type == kind and cell.value == value,
                    "Workbook changed a value or type during readback")
    return sheet


def _report_matrix(headers, rows, comparisons, citation):
    def escape(x):
        # Escape inline HTML and links while preserving literal numeric comparisons.
        text = re.sub(r"<(?=[!/?a-zA-Z])", "&lt;", str(x).replace("&", "&amp;"))
        return text.replace("\\", "\\\\").replace("|", "\\|").replace("[", "\\[")

    def line(items):
        return "| " + " | ".join(map(escape, items)) + " |"
    lines = ["# Comparison matrix", "", line(headers + ["Comparison"]),
             line(["---"] * (len(headers) + 1))]
    lines.extend(line(row + [expr]) for row, expr in zip(rows, comparisons))
    lines.extend(["", "Source - " + escape(citation), ""])
    return "\n".join(lines).encode("utf-8")


def render(root, dest, names, spec):
    from openpyxl import load_workbook
    fields = {"sheet_file": ".xlsx", "json_file": ".json", "matrix_file": ".md"}
    require(type(spec) is dict and set(spec) == set(fields) | {
        "template", "headers", "rows", "totals", "citation", "comparisons"}, "Invalid report fields")
    _report_path(root)
    _report_path(dest)
    leaf(dest.name)
    require(root.is_dir() and dest.suffix.lower() == ".zip" and not dest.exists(),
            "Invalid source directory or archive already present")
    require(type(names) is list and len(names) == 3 and all(type(n) is str for n in names)
            and len(set(map(key, names))) == 3, "Expected three distinct archive members")
    for field, ext in fields.items():
        name = _report_text(spec[field], 255)
        leaf(name)
        require(name in names and Path(name).suffix.lower() == ext, "Unexpected report filename")
    parts = _report_text(spec["template"], 4096).split("/")
    for part in parts:
        leaf(part)
    source = root.joinpath(*parts)
    _report_path(source)
    require(root in source.parents and source.suffix.lower() == ".xlsx", "Invalid template path")
    info = source.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
            and 0 < info.st_size <= 45_000_000, "Invalid template file")

    headers, rows = spec["headers"], spec["rows"]
    totals, comparisons = spec["totals"], spec["comparisons"]
    require(type(headers) is list and 0 < len(headers) <= 16384
            and len({key(_report_text(h)) for h in headers}) == len(headers), "Invalid headers")
    require(type(rows) is list and 0 < len(rows) <= 1048575 and type(comparisons) is list
            and len(rows) == len(comparisons), "Expected one comparison per record")
    for row, expr in zip(rows, comparisons):
        _report_text(expr)
        require(type(row) is list and len(row) == len(headers), "Invalid row width")
        for value in row:
            if type(value) is not bool and not _report_number(value):
                _report_text(value)
    require(type(totals) is dict and totals and all(_report_number(v) for v in totals.values())
            and len({key(_report_text(k)) for k in totals}) == len(totals), "Invalid numeric totals")
    matrix = _report_matrix(headers, rows, comparisons, _report_text(spec["citation"], 1024))
    summary = (json.dumps(totals, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode()

    with tempfile.TemporaryDirectory() as folder:
        stage = Path(folder)
        workbook, report, notes = (stage / spec[f] for f in fields)
        with source.open("rb") as stream:
            require(os.path.samestat(info, os.fstat(stream.fileno())), "Template changed")
            with ZipFile(stream) as z:
                require(sum(f.file_size for f in z.infolist()) <= 100_000_000, "Oversized template")
            book = load_workbook(stream)
        try:
            sheet = _report_sheet(book, headers, [])
            for r, row in enumerate(rows, 2):
                for col, value in enumerate(row, 1):
                    sheet.cell(r, col, value)
            with workbook.open("xb") as out:
                book.save(out)
        finally:
            book.close()
        check_book = load_workbook(workbook)
        try:
            require(check_book.sheetnames == book.sheetnames, "Workbook sheets changed")
            _report_sheet(check_book, headers, rows)
        finally:
            check_book.close()
        for path, data in [(report, summary), (notes, matrix)]:
            with path.open("xb") as out:
                out.write(data)
            require(path.read_bytes() == data, "Report readback failed")
        require(json.loads(report.read_text(encoding="utf-8")) == totals, "Totals changed")
        return package(stage, dest, names, exclusive=True)
