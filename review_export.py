"""Post-run checks only. Never mounted in the Pi container or used for inference."""
import argparse
from pathlib import Path
import json
import re
import sys
from zipfile import ZipFile
from package_guard import validate


def require(value, why):
    if not value:
        raise ValueError(why)


def inspect(entry, kit_review):
    report = json.loads(Path(kit_review).read_bytes())
    require(report["accepted"], "kit artifacts rejected this entry")
    rows = [t for t in report["tasks"] if t["id"] == "foundation-strategy"]
    require(len(rows) == 1, "missing or duplicate task ID")
    record = rows[0]
    require(record["status"] == "ok" and record["files"] == 1 and not record["edited"],
            "foundation export missing, edited or unusable")
    root = Path(entry) / "artifacts"
    saved = json.loads((root / "manifest.json").read_bytes())["tasks"][record["id"]]
    require(saved.get("ended") == "ok" and not saved.get("skipped"), "incomplete trial")
    require(len(saved["files"]) == 1, "expected one delivery")
    location = next(iter(saved["files"]))
    require(re.fullmatch(r"(?:filesystem/){1,2}dc_structural__foundation_strategy__blind/output/submission\.zip", location),
            "unexpected destination")
    path = root / record["id"] / "files" / location
    require(path.is_file() and not path.is_symlink() and 0 < path.stat().st_size < 25000000,
            "missing or oversized package")
    expected = {"foundation_geometry.json", "ground_improvement_plan.json",
                "foundation_schedule.xlsx", "foundation_feasibility_matrix.md",
                "constraint_register.xlsx", "design_basis.md"}
    with ZipFile(path) as archive:
        require(sorted(archive.namelist()) == sorted(expected), "wrong archive inventory")
        require(sum(p.file_size for p in archive.infolist()) <= 256*1024*1024, "review oversized expansion manually")
        for f in expected:
            validate(f, archive.read(f))
        basis = archive.read("design_basis.md").decode("utf-8-sig")
        block = re.match(r"\s*```json\s*\n(.*?)\n\s*```\s*(.+)", basis, re.S)
        require(block and block[2].strip(), "missing opening JSON or design narrative")
        data = json.loads(block[1])
        require(all(k in data for k in ("frost", "pads", "campus", "rejected_criteria")), "incomplete design basis")
        require(set(data["pads"]) == {f"CR-P{i}" for i in range(1, 7)}, "incomplete pad coverage")
    print("Six required files passed structural checks. Score and engineering quality require separate review.")
    print("Local trial reward:", saved.get("reward"))


if __name__ == "__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("entry")
    cli.add_argument("kit_review")
    args=cli.parse_args()
    try:
        inspect(args.entry, args.kit_review)
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(str(exc))
