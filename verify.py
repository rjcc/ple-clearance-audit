"""Read-only engineering checks for the task container. Apache-2.0."""

import json
import math
from pathlib import Path
import re
import stat
import sys
import zipfile


# Dimension, SI scale. Deliberately exclude affine temperatures and ambiguous units.
UNITS = {
    "length": {"m": 1, "mm": .001, "cm": .01, "in": .0254, "ft": .3048},
    "area": {"m2": 1, "mm2": 1e-6, "ft2": .3048**2, "in2": .0254**2},
    "force": {"N": 1, "kN": 1000, "lbf": 4.4482216152605, "kip": 4448.2216152605},
    "pressure": {"Pa": 1, "kPa": 1e3, "MPa": 1e6, "psi": 6894.757293168, "ksi": 6894757.293168},
    "power": {"W": 1, "kW": 1e3, "MW": 1e6},
    "apparent power": {"VA": 1, "kVA": 1e3, "MVA": 1e6},
    "voltage": {"V": 1, "kV": 1e3},
    "current": {"A": 1, "mA": .001, "kA": 1e3},
    "energy": {"J": 1, "kJ": 1e3, "Wh": 3600, "kWh": 3600000},
    "flow": {"m3/s": 1, "L/s": .001, "cfm": .3048**3 / 60, "USgpm": .003785411784 / 60},
}
SCALE = {u: (d, s) for d, group in UNITS.items() for u, s in group.items()}
LIMIT = 4 * 1024 * 1024


def number(x):
    if type(x) not in (int, float) or not math.isfinite(x):
        raise ValueError("expected a finite number")
    return x


def convert(x, u, y, v, tolerance=0):
    if u not in SCALE or v not in SCALE:
        raise ValueError("unsupported unit, consult UNITS")
    d1, k1 = SCALE[u]
    d2, k2 = SCALE[v]
    if d1 != d2:
        raise ValueError(f"{d1} cannot convert directly to {d2}")
    want = number(number(x) * k1 / k2)
    if not math.isclose(want, number(y), rel_tol=1e-6, abs_tol=number(tolerance)):
        raise ValueError(f"expected {want:.9g} {v}, got {y} {v}")


def gap(a, b, minimum):
    """Exact for closed axis-aligned rectangular solids, conservative for envelopes."""
    if number(minimum) < 0:
        raise ValueError("minimum clearance must be nonnegative")
    for box in (a, b):
        if not isinstance(box, list) or len(box) != 6 or any(
            number(box[i]) >= number(box[i+3]) for i in range(3)
        ):
            raise ValueError("expected [xmin,ymin,zmin,xmax,ymax,zmax], strictly increasing")
    delta = [max(b[i] - a[i+3], a[i] - b[i+3]) for i in range(3)]
    if max(delta) < 0:
        raise ValueError("bounding boxes overlap in all axes, inspect actual solids")
    separation = number(math.hypot(*(max(x, 0) for x in delta)))
    if separation < minimum and not math.isclose(separation, minimum, rel_tol=1e-10):
        raise ValueError(f"gap {separation:.9g} below minimum {minimum}")


def regular(name):
    p = Path(name)
    info = p.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_size == 0:
        raise ValueError("expected a nonempty regular file")
    return p, info.st_size


def literal(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("expected nonblank source text")
    return re.compile(r"(?<!\w)" + re.escape(" ".join(value.split())) + r"(?!\w)")


def source(name, snippet, asset=None):
    p, size = regular(name)
    if size > LIMIT:
        raise ValueError("use a short, identified text extraction under 4 MiB")
    quote = literal(snippet)
    text = p.read_text(encoding="utf-8-sig")
    if not quote.search(" ".join(text.split())):
        raise ValueError("quoted text absent, reopen source at the cited location")
    if asset is not None:
        tag = literal(asset)
        for line in text.splitlines():
            line = " ".join(line.split())
            if tag.search(line) and quote.search(line):
                return
        raise ValueError("no line contains both the quote and expected asset, recheck assignment")


def artifact(name):
    p, size = regular(name)
    ext = p.suffix.lower()
    if ext == ".json":
        if size > LIMIT:
            raise ValueError("JSON too large to verify, parse separately")
        json.loads(p.read_bytes(), parse_constant=number)
    if ext in {".pdf", ".ifc"}:
        with p.open("rb") as f:
            head = f.read(512)
            f.seek(max(size - 1024, 0))
            tail = f.read()
        first, last = ((b"%PDF-", b"%%EOF") if ext == ".pdf"
                       else (b"ISO-10303-21;", b"END-ISO-10303-21;"))
        if first not in head or last not in tail:
            raise ValueError("missing expected file header or end marker")
    if ext in {".xlsx", ".docx", ".pptx"}:
        key = {".xlsx": "xl/workbook.xml", ".docx": "word/document.xml",
               ".pptx": "ppt/presentation.xml"}[ext]
        with zipfile.ZipFile(p) as z:
            if z.getinfo(key).file_size == 0:
                raise ValueError("empty Office document part")


def inspect(spec):
    tests = {"files": artifact, "sources": source, "units": convert, "gaps": gap}
    if not isinstance(spec, dict) or not spec.get("files") or set(spec) - tests.keys():
        raise ValueError("files list required, other allowed keys are sources, units, gaps")
    failures, count = [], 0
    for key, fn in tests.items():
        rows = spec.get(key, [])
        if not isinstance(rows, list) or len(rows) > 32:
            raise ValueError(f"{key} must be a list with at most 32 items")
        for index, row in enumerate(rows):
            count += 1
            try:
                args = [row] if key == "files" else row
                if not isinstance(args, list):
                    raise ValueError("expected a list of arguments")
                fn(*args)
            except (OSError, ValueError, TypeError, KeyError, OverflowError,
                    RecursionError, zipfile.BadZipFile) as exc:
                failures.append(f"{key}[{index}]: {str(exc)[:140]}")
    return {"checked": count, "failed": len(failures), "issues": failures[:8]}


if __name__ == "__main__":
    try:
        raw = sys.stdin.buffer.read(65537)
        if len(raw) > 65536:
            raise ValueError("limit input to 64 KiB")
        result = inspect(json.loads(raw))
    except (ValueError, RecursionError) as exc:
        print(f"Invalid verification request: {str(exc)[:140]}")
        sys.exit(2)
    print(json.dumps(result))
    sys.exit(int(bool(result["failed"])))
