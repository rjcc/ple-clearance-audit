"""Secondary analysis of HF's public PLE tables. No model or judge is called."""
from hashlib import sha1
from itertools import combinations
from pathlib import Path
from statistics import mean
from urllib.request import urlopen
import json
import re
import sys

REF = "20ac2ffd2d1b90e51ede54630d1c822440e68c1b"
URL = f"https://raw.githubusercontent.com/NielsRogge/harbor-hf-jobs/{REF}/docs/HANDOFF.md"
BLOB = "ca09ba209baf5b218ef8c8731abdea02666ee6e9"
HALL = {"data-hall-mep-routing", "data-hall-mep-routing-offset"}


def read_tables(raw, tasks):
    # Check the pinned public file's Git object ID before reading its tables.
    oid = sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    assert oid == BLOB, (oid, BLOB)
    data = {}
    control = {}
    for block in re.split(r"(?m)^#{2,3} Results: ", raw.decode("utf-8"))[1:]:
        title, body = block.split("\n", 1)
        if "dataset 9ca4de8" not in title:
            continue
        name, desc = title.split(", ", 1)
        if desc.startswith("terminus-2 ") and "150-turn cap" in desc:
            target = data
        elif name == "Kimi-K3.1-Pro" and desc.startswith("codex "):
            target = control
        else:
            continue
        rows = {}
        for line in body.splitlines():
            if not re.match(r"^\| [a-z0-9-]+ \| 3 \|", line):
                continue
            _, task, _, cells, reported, *_ = map(str.strip, line.split("|"))
            assert task not in rows
            parts = [s.strip() for s in cells.split(",")]
            assert len(parts) == 3 and all(re.fullmatch(r"[01]\.\d{3}", x) for x in parts)
            triple = tuple(int(x.replace(".", "")) for x in parts)
            assert max(triple) <= 1000 and abs(mean(triple) - 1000*float(reported)) < 1.01
            rows[task] = triple
        assert set(rows) == tasks, (name, set(rows) ^ tasks)
        assert name not in target
        target[name] = rows
    assert len(data) == 6 and len(tasks) == 29 and len(control) == 1
    return data, control


def family(model):
    return model.split("-")[0]


def span(triple):
    return max(triple) - min(triple)


def possible_gain(triple):
    # Average of the three possible two-attempt maxima minus a random single.
    result = mean(max(pair) for pair in combinations(triple, 2)) - mean(triple)
    assert abs(result - span(triple)/3) < 1e-9
    return result / 1000


def evaluate(train, test, tasks, budget):
    # Each training model contributes exactly three observations for each task.
    assert 0 <= budget <= len(tasks)
    def ranking(key):
        return sorted(tasks, key=lambda t: (key(t), t))[:budget]
    varied = ranking(lambda t: -sum(span(r[t]) for r in train))
    hard = ranking(lambda t: sum(sum(r[t]) for r in train))
    gains = {t: possible_gain(test[t]) for t in tasks}
    def capture(chosen):
        return sum(gains[t] for t in chosen) / len(tasks)
    random = mean(gains.values()) * budget / len(tasks)
    return (capture(hard), random, capture(varied)), varied


def main(raw, tasks):
    data, control = read_tables(raw, tasks)
    assert len(set(map(family, data))) == 4
    zeros = {t: sum(r[t].count(0) for r in data.values()) for t in tasks}
    print("HF terminus-2, six models, 29 tasks, three trials each, dataset 9ca4de8")
    for t in sorted(zeros, key=lambda t: (-zeros[t], t)):
        print(t, "reported zeros / 18:", zeros[t])
    for t in sorted(HALL):
        print("Separate Kimi/Codex check", t, [v/1000 for v in control["Kimi-K3.1-Pro"][t]])
    def training(model):
        return [r for n,r in data.items() if family(n) != family(model)]
    print("Gains assume correct selection from an unordered pair. Zero gain under random selection.")
    print("model | single | hard | random | spread | tasks picked for spread")
    for m,r in data.items():
        base = mean(mean(v) for v in r.values()) / 1000
        row, picked = evaluate(training(m), r, tasks, 8)
        print(m, f"{base:.6f}", *(f"{v:.6f}" for v in row), ", ".join(picked))
    for group in [tasks, tasks - HALL]:
        print("Tasks:",len(group), "budget | hard | random | spread | spread beats random (of 6)")
        for k in [0, 4, 8, 12, 16, 20, 24, len(group)]:
            runs = [evaluate(training(m), r, group, k)[0] for m,r in data.items()]
            a,b,c = map(mean, zip(*runs))
            if k in (0,len(group)):
                assert max(a,b,c)-min(a,b,c) < 1e-12
            print(k, f"{a:.6f} {b:.6f} {c:.6f}", sum(z-y>1e-12 for _,y,z in runs))
            if k == 8:
                print("75% accurate pair selection, spread gain", f"{0.5*c:.6f}")
    for m,r in control.items():
        print("Separate Codex transfer, eight retries, hard/random/spread", evaluate(training(m), r, tasks, 8)[0])


if __name__ == "__main__":
    tasks = set(json.loads((Path(sys.argv[1]) / "artifacts/manifest.json").read_bytes())["tasks"])
    if len(sys.argv)>2:
        raw = Path(sys.argv[2]).read_bytes()
    else:
        with urlopen(URL, timeout=30) as response:
            raw = response.read()
    main(raw, tasks)
