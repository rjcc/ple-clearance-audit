"""Package existing deliverables and replace a prior ZIP only after readback.

Usage: python3 package_guard.py STAGING_DIR OUTPUT.zip NAME [NAME ...]
Pass the complete list of required root filenames. Only those files are
included. Structural checks cannot verify engineering content or completeness.
"""
import argparse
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


def populated_cell(cell, strings):
    if (cell.findtext("{*}f") or "").strip():
        return True
    inline = cell.find("{*}is")
    if inline is not None:
        return meaningful(rich_text(inline))
    value = (cell.findtext("{*}v") or "").strip()
    if value and cell.get("t") == "s":
        require(value.isdecimal() and int(value) < len(strings), "bad shared string index")
        value = strings[int(value)]
    return meaningful(value)


def office(data, spreadsheet):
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
        for sheet in sheets:
            rid = next((v for k, v in sheet.items() if k.endswith("}id")), None)
            path = refs.get(rid)
            require(rid and path and sheet.get("name"), "missing sheet reference")
            root = doc(part(path))
            for cell in root.iterfind("{*}sheetData/{*}row/{*}c"):
                populated |= populated_cell(cell, strings)
        require(populated, "workbook has no populated worksheets")


def validate(name, data):
    ext = Path(name).suffix.lower()
    require(data.strip(), f"{name} is empty")
    if ext in {".xlsx", ".docx"}:
        office(data, ext == ".xlsx")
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
        require(meaningful(data.decode("utf-8-sig")), "empty document or placeholder")


def package(stage, output, names, *, receipt=False, exclusive=False):
    stage, output = Path(stage), Path(output)
    names = list(names)
    require(names and len(set(map(key, names))) == len(names), "missing or duplicate names")
    require(output.suffix.lower() == ".zip", "expected .zip output")
    require(not any(p.is_symlink() for p in (stage, *stage.parents, output, *output.parents)),
            "linked staging or output path")
    files, identities = {}, set()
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
            validate(name, files[name])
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
    return {"sizes": sizes, "readback": preview} if receipt else sizes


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
