"""Package existing deliverables and replace a prior ZIP only after readback.

Usage: python3 package_guard.py STAGING_DIR OUTPUT.zip NAME [NAME ...]
Pass the complete list of required root filenames. Only those files are
included. Structural checks cannot verify engineering content or completeness.
"""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import stat
import tempfile
import unicodedata
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile


def require(condition, message):
    if not condition:
        raise ValueError(message)


def key(name):
    return unicodedata.normalize("NFKC", name).casefold()


def leaf(name):
    s = key(name)
    require(s and not re.search(r'[\\/:*?"<>|\x00-\x1f]', s)
            and s.strip() == s and not s.endswith(".")
            and not re.fullmatch(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", s),
            f"unsafe filename {name!r}")


def meaningful(text):
    return text.strip(" \n\r\t#*_'.-[]<>").casefold() not in {
        "", "todo", "tbd", "placeholder", "draft placeholder", "fill me in"}


def rich_text(node):
    # Shared and inline strings may span multiple formatting runs.
    return "".join(t.text or "" for t in node.findall("{*}t") + node.findall("{*}r/{*}t"))


def cell_text(cell, strings):
    formula = (cell.findtext("{*}f") or "").strip()
    if formula:
        return "=" + formula
    inline = cell.find("{*}is")
    if inline is not None:
        return rich_text(inline).strip()
    value = (cell.findtext("{*}v") or "").strip()
    if value and cell.get("t") == "s":
        require(value.isdecimal() and int(value) < len(strings), "bad shared string index")
        value = strings[int(value)].strip()
    return value


def populated_cell(cell, strings):
    return meaningful(cell_text(cell, strings))


def table_warnings(root, strings):
    """Advisories for rectangular exports. Never reject legitimate uniform data."""
    rows = []
    for row in root.iterfind("{*}sheetData/{*}row"):
        record = {}
        for cell in row.iterfind("{*}c"):
            addr = re.fullmatch(r"([A-Z]{1,3})[1-9][0-9]*", cell.get("r", ""))
            if not addr:
                return []
            value = cell_text(cell, strings)
            if meaningful(value):
                record[addr[1]] = value
        if record:
            rows.append(record)
        if len(rows) > 513 or len(record) > 128:
            return []  # avoid drawing conclusions from a partial table
    if len(rows) < 5:
        return []
    header, *data = rows
    cols = list(header)
    if (len(cols) < 3 or len(set(header.values())) != len(cols)
            or not all(cols[0] in row and row.keys() <= header.keys() for row in data)):
        return []
    warnings = []
    blank = [c for c in cols if all(c not in row for row in data)]
    if blank:
        warnings.append("No data in headed columns " + ", ".join(blank[:10]) +
                        f" across {len(data)} rows. Check required fields.")
    payload = {tuple(row.get(c) for c in cols[1:]) for row in data}
    if len(payload) == 1 and len({row[cols[0]] for row in data}) > 1:
        warnings.append(f"All {len(data)} rows repeat the same values outside column {cols[0]}. "
                        "Check each record against its own source.")
    numeric_text = [c for c in cols[1:] if all(
        re.fullmatch(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)", row.get(c, "")) for row in data)]
    if len(numeric_text) >= 2:
        # Excel string cells can look identical to numbers. Preserve identifiers as text.
        string_cols = set(numeric_text)
        for row in root.iterfind("{*}sheetData/{*}row"):
            for cell in row.iterfind("{*}c"):
                if cell.get("t", "n") not in ("s", "inlineStr", "str"):
                    string_cols.discard(cell.get("r", "").rstrip("0123456789"))
        if len(string_cols) >= 2:
            warnings.append("Numeric-looking data stored entirely as text in columns " +
                            ", ".join(sorted(string_cols)[:10]) + ". Verify types and units.")
    return warnings


def office(data, spreadsheet, warnings=None):
    with ZipFile(io.BytesIO(data)) as z:
        seen = set()
        for f in z.infolist():
            for part in f.orig_filename.removesuffix("/").split("/"):
                leaf(part)
            k = key(f.filename.rstrip("/"))
            require(k not in seen and not stat.S_ISLNK(f.external_attr >> 16),
                    f"duplicate or linked Office entry {f.filename}")
            seen.add(k)
        require(z.testzip() is None, "damaged Office member")
        doc = lambda path: ET.fromstring(z.read(path))
        doc("[Content_Types].xml")
        doc("_rels/.rels")
        if not spreadsheet:
            body = doc("word/document.xml").find("{*}body")
            require(body is not None and (meaningful("".join(body.itertext()))
                    or body.find(".//{*}drawing") is not None), "empty document")
            return
        sheets = doc("xl/workbook.xml").findall("{*}sheets/{*}sheet")
        rels = [r for r in doc("xl/_rels/workbook.xml.rels") if r.get("TargetMode") != "External"]
        refs = {r.get("Id"): r.get("Target") for r in rels}
        part = lambda p: p[1:] if p.startswith("/") else "xl/" + p
        table = next((r.get("Target") for r in rels if r.get("Type", "").endswith("/sharedStrings")),
                     "sharedStrings.xml")
        strings = [rich_text(s) for s in doc(part(table)).findall("{*}si")] if (
            table and part(table) in z.namelist()) else []
        populated = False
        for index, sheet in enumerate(sheets, 1):
            rid = next((v for k, v in sheet.items() if k.endswith("}id")), None)
            path = refs.get(rid)
            require(rid and path and sheet.get("name"), "missing sheet reference")
            root = doc(part(path))
            if warnings is not None and len(warnings) < 12:
                warnings.extend(f"Sheet {index}. {msg}" for msg in table_warnings(root, strings))
            for cell in root.iterfind("{*}sheetData/{*}row/{*}c"):
                populated |= populated_cell(cell, strings)
        require(populated, "workbook has no populated worksheets")


def validate(name, data, warnings=None):
    ext = Path(name).suffix.lower()
    require(data.strip(), f"{name} is empty")
    if ext in {".xlsx", ".docx"}:
        office(data, ext == ".xlsx", warnings)
    elif ext == ".pdf":
        require(data.startswith(b"%PDF-") and b"startxref" in data
                and data.rstrip().endswith(b"%%EOF"), "invalid PDF envelope")
    elif ext == ".json":
        def number(token):
            value = float(token)
            require(math.isfinite(value), f"invalid JSON number {token}")
            return value
        def unique(pairs):
            result = dict(pairs)
            require(len(result) == len(pairs), "duplicate JSON key")
            return result
        value = json.loads(data, parse_constant=number, parse_float=number, object_pairs_hook=unique)
        require(value not in (None, [], {}) and (not isinstance(value, str)
                or meaningful(value)), "empty JSON or placeholder")
    elif ext in {".md", ".txt", ".markdown"}:
        text = data.decode("utf-8-sig")
        require(meaningful(text), "empty document or placeholder")
        if (warnings is not None and re.search(r"(?:^|[ _.-])matrix(?:[ _.-]|$)", name, re.I)
                and not re.search(r"\d|[|].+[|]|\t.*\t", text)):
            warnings.append("No digits or tabular rows in the matrix. Check item coverage, calculations and comparisons.")


def package(stage, output, names, *, receipt=False, exclusive=False):
    stage, output = Path(stage), Path(output)
    names = list(names)
    require(names and len(set(map(key, names))) == len(names), "missing or duplicate names")
    require(output.suffix.lower() == ".zip", "expected .zip output")
    require(not any(p.is_symlink() for p in (stage, *stage.parents, output, *output.parents)),
            "linked staging or output path")
    files, identities, reviews = {}, set(), {}
    for name in names:
        leaf(name)
        src = stage / name
        info = src.lstat()
        ident = (info.st_dev, info.st_ino)
        require(stat.S_ISREG(info.st_mode) and ident not in identities
                and not (output.exists() and output.samefile(src)), f"linked or aliased {name}")
        identities.add(ident)
        with src.open("rb") as stream:
            require(os.path.samestat(info, os.fstat(stream.fileno())), "source changed")
            files[name] = stream.read()
        try:
            issues = [] if receipt and len(reviews) < 12 else None
            validate(name, files[name], issues)
            if issues:
                reviews[name] = issues[:12]
        except (ValueError, BadZipFile, KeyError, ET.ParseError) as exc:
            raise ValueError(f"{name}: {exc}") from exc
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=output.parent, suffix=".zip")
    try:
        with os.fdopen(fd, "wb") as stream:
            with ZipFile(stream, "w", ZIP_DEFLATED) as archive:
                for name, data in files.items():
                    archive.writestr(name, data)
            stream.flush()
            os.fsync(stream.fileno())
        preview = {}
        remaining = 2048
        with ZipFile(temp) as archive:
            require(archive.namelist() == names, "archive inventory mismatch")
            for name, data in files.items():
                recovered = archive.read(name)
                require(recovered == data, f"readback failed for {name}")
                if (receipt and len(name.encode()) + len(data) <= remaining and len(data) <= 512
                        and Path(name).suffix.lower() in {".txt", ".md", ".markdown", ".json", ".csv"}):
                    try:
                        preview[name] = recovered.decode("utf-8")
                        remaining -= len(name.encode()) + len(data)
                    except UnicodeDecodeError:
                        pass
        if exclusive and receipt and reviews:
            with open(temp, "rb") as draft:
                digest = hashlib.sha256()
                for block in iter(lambda: draft.read(1024*1024), b""):
                    digest.update(block)
                fingerprint = digest.hexdigest()
        if exclusive:
            if os.name == "nt":
                os.rename(temp, output)  # On Windows rename refuses an existing file.
            else:
                os.link(temp, output)
        else:
            os.replace(temp, output)
    finally:
        Path(temp).unlink(missing_ok=True)
    sizes = {name: len(data) for name, data in files.items()}
    if not receipt:
        return sizes
    meta = {"sizes": sizes, "readback": preview}
    if reviews:
        meta["review"] = reviews
        if exclusive:
            meta["draft_sha256"] = fingerprint
    return meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exclusive", action="store_true")
    parser.add_argument("--receipt", action="store_true")
    parser.add_argument("stage")
    parser.add_argument("output")
    parser.add_argument("names", nargs="+")
    args = parser.parse_args()
    try:
        print(json.dumps(package(args.stage, args.output, args.names, receipt=args.receipt, exclusive=args.exclusive)))
    except (ValueError, OSError, BadZipFile, RuntimeError, NotImplementedError) as exc:
        parser.error(str(exc))
