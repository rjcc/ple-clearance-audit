"""Read one small CSV and preview exact sums grouped by explicitly named keys."""
import csv
from decimal import Decimal, Inexact, Rounded, localcontext
import io
import json
import os
from pathlib import Path
import re
import stat
import sys


SKIP = {"out", "output", "outputs", "test", "tests", "verifier", "verifiers", "__pycache__"}
NUMBER = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]{1,3})?")


def require(ok):
    if not ok:
        raise ValueError("no unambiguous bounded summary")


def excluded(path):
    return (path.name.startswith(".") or path.name.casefold() in SKIP or path.is_symlink()
            or bool(getattr(path, "is_junction", lambda: False)()))


def select(root, dest, keys):
    require(root.is_absolute() and root != root.parent and ".." not in root.parts)
    require(root.is_dir() and not any(excluded(p) for p in (root, *root.parents)))
    require(dest.suffix.casefold() == ".zip" and ".." not in dest.parts)
    out = (root / dest).parent
    require(1 <= len(keys) <= 8 and len(set(keys)) == len(keys) and all(k.strip() for k in keys))
    found = None
    budget, entries = 4 << 20, 2048
    pending = [root]
    while pending:
        base = pending.pop()
        for p in base.iterdir():
            entries -= 1
            require(entries >= 0)
            if p == out or excluded(p):
                continue
            if p.is_dir():
                pending.append(p)
                continue
            if p.suffix.casefold() != ".csv" or not p.is_file():
                continue
            info = p.lstat()
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 1 << 20)
            budget -= info.st_size
            require(budget >= 0)
            with p.open("rb") as f:
                require(os.path.samestat(info, os.fstat(f.fileno())))
                raw = f.read(info.st_size + 1)
            require(len(raw) == info.st_size and b"\0" not in raw)
            stream = io.StringIO(raw.decode("utf-8-sig"), newline="")
            while True:
                start = stream.tell()
                line = stream.readline()
                if not line or not line.lstrip().startswith("#"):
                    stream.seek(start)
                    break
            reader = csv.reader(stream, strict=True)
            headers = next(reader, [])
            if not set(keys).issubset(headers):
                continue
            require(found is None and len(set(headers)) == len(headers) <= 64)
            require(all(h.strip() and len(h) <= 128 for h in headers))
            found = (p.relative_to(root).as_posix(), headers, reader)
    require(found is not None)
    return found


def preview(root, dest, keys):
    source, headers, reader = select(Path(root), Path(dest), keys)
    indexes = [headers.index(k) for k in keys]
    totals = {i: Decimal(0) for i in range(len(headers)) if i not in indexes}
    groups = {}
    count = 0
    with localcontext() as ctx:
        ctx.prec = 80
        ctx.traps[Inexact] = ctx.traps[Rounded] = True
        for row in reader:
            count += 1
            require(count <= 10000 and len(row) == len(headers))
            key = tuple(row[i] for i in indexes)
            require(all(v.strip() and len(v) <= 128 for v in key))
            group = groups.setdefault(key, {})
            require(len(groups) <= 128)
            for i in list(totals):
                s = row[i].strip()
                if not NUMBER.fullmatch(s):
                    del totals[i]  # Discard this field in every group, including earlier rows.
                    continue
                require(len(s) <= 64)
                n = Decimal(s)
                require(-30 <= n.as_tuple().exponent <= 30 and n.adjusted() <= 30)
                totals[i] += n
                group[i] = group.get(i, Decimal(0)) + n
    require(count and totals)

    def values(data):
        return {headers[i]: format(data[i], "f") for i in totals}

    return {"source": source, "keys": keys, "rows": count, "totals": values(totals),
            "groups": [{"id": list(k), "sums": values(g)} for k, g in groups.items()]}


if __name__ == "__main__":
    try:
        result = json.dumps(preview(sys.argv[1], sys.argv[2], sys.argv[3:]), separators=(",", ":"))
        require(len(result) <= 3197)  # Include the platform newline in the byte bound.
    except Exception:
        result = "{}"
    print(result)
