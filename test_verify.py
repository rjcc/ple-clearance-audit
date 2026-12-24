"""Offline controls and seeded faults. No model, network, Docker or dev data."""

import asyncio
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch
import zipfile

import verify


def fixtures(folder):
    root = Path(folder)
    report = root / "report.json"
    report.write_text('{"level":2}', encoding="utf-8")
    evidence = root / "schedule.txt"
    evidence.write_text("Panel A   480 V\nPanel B 208 V\nMain valve  12 in", encoding="utf-8")
    baseline = {
        "files": [str(report)],
        "sources": [[str(evidence), "480 V", "Panel A"]],
        "units": [[12, "in", 304.8, "mm"]],
        "gaps": [[[0, 0, 0, 1, 1, 1], [4, 5, 0, 6, 7, 1], 5]],
    }
    (root / "blank.txt").touch()
    (root / "truncated.json").write_text('{"x":')
    (root / "bad.pdf").write_bytes(b"%PDF-1.6")
    (root / "bad.ifc").write_bytes(b"ISO-10303-21;")
    with zipfile.ZipFile(root / "bad.xlsx", "w") as z:
        z.writestr("docProps/app.xml", "<Properties/>")
    faults = {
        "files": [str(root / name) for name in
                  ("absent.txt", "blank.txt", "truncated.json", "bad.pdf", "bad.ifc", "bad.xlsx")],
        "sources": [[str(evidence), "Panel A 240 V"], [str(evidence), "2 in"],
                    [str(evidence), "208 V", "Panel A"]],
        "units": [[12, "in", 30.48, "mm"], [1, "kVA", 1, "kW"],
                  [1, "ft2", .3048, "m2"], [100, "kPa", 100, "kN"]],
        "gaps": [[[0, 0, 0, 1, 1, 1], [4, 5, 0, 6, 7, 1], 5.01],
                 [[0, 0, 0, 1, 1, 1], [.99, 0, 0, 2, 1, 1], 0],
                 [[1, 0, 0, 0, 1, 1], [4, 5, 0, 6, 7, 1], 0]],
    }
    return baseline, faults


class TestChecks(unittest.TestCase):

    def test_faults(self):
        with tempfile.TemporaryDirectory() as folder:
            baseline, faults = fixtures(folder)
            self.assertEqual(verify.inspect(baseline)["failed"], 0)
            detected = [0, 0, 0, 0]
            total = 0
            for group, samples in faults.items():
                for sample in samples:
                    spec = copy.deepcopy(baseline)
                    spec[group] = [sample]
                    total += 1
                    # Same fixture with increasingly broad checks.
                    p = Path(spec["files"][0])
                    detected[0] += not (p.is_file() and p.stat().st_size)
                    detected[1] += verify.inspect({"files": spec["files"]})["failed"]
                    literal_only = dict(spec, sources=[row[:2] for row in spec["sources"]])
                    detected[2] += verify.inspect(literal_only)["failed"]
                    result = verify.inspect(spec)
                    self.assertEqual(result["failed"], 1, result)
                    self.assertTrue(result["issues"][0].startswith(group))
                    detected[3] += result["failed"]
            print(f"{total} synthetic faults. Nonempty / structure / +quotes, units, gaps / +asset: {detected}")
            self.assertEqual(detected, [2, 6, 15, 16])

    def test_controls(self):
        with tempfile.TemporaryDirectory() as folder:
            spec, _ = fixtures(folder)
            spec["units"].extend([[1, "ft2", 144, "in2"], [1, "kWh", 3600, "kJ"],
                                  [1, "psi", 6.895, "kPa", .001], [60, "cfm", 28.316846592, "L/s"]])
            spec["gaps"].extend([[[0, 0, 0, 1, 1, 1], [1, 0, 0, 2, 1, 1], 0],
                                 [[0, 0, 0, 1, 1, 1], [0, 0, 3, 1, 1, 4], 2]])
            actual = subprocess.run(
                [sys.executable, "-I", "-B", verify.__file__], capture_output=True,
                input=json.dumps(spec).encode(), timeout=5, check=True)
            self.assertEqual(json.loads(actual.stdout), {"checked": 10, "failed": 0, "issues": []})

    def test_limits(self):
        for spec in ({}, {"files": []}, {"files": ["x"] * 33}, {"files": ["x"], "wrong": []}):
            with self.assertRaises(ValueError):
                verify.inspect(spec)
        for x in (True, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                verify.convert(x, "ft", x, "ft")

    def test_known_blind_spot(self):
        # If the agent also supplies the wrong asset, the checker lacks an
        # independent link between the requested device and the report.
        with tempfile.TemporaryDirectory() as folder:
            spec, _ = fixtures(folder)
            evidence = Path(spec["sources"][0][0])
            evidence.write_text("Panel A 480 V\nPanel B 208 V", encoding="utf-8")
            Path(spec["files"][0]).write_text('{"Panel A":208}', encoding="utf-8")
            spec["sources"][0][1:] = ["208 V", "Panel B"]
            self.assertEqual(verify.inspect(spec)["failed"], 0)


class TestHandoff(unittest.IsolatedAsyncioTestCase):

    async def test_relay(self):
        # Load the real challenger against an in-memory stand-in for taskbridge.
        spec = importlib.util.spec_from_file_location("harness", Path(__file__).with_name("harness.py"))
        harness = importlib.util.module_from_spec(spec)
        with patch.dict(sys.modules, {"taskbridge": SimpleNamespace(TaskError=ValueError)}):
            spec.loader.exec_module(harness)
        session = SimpleNamespace(cancelled=asyncio.Event(), time_left=lambda: 300,
                                  write_file=AsyncMock(side_effect=lambda path, code: len(code)))
        note = await harness.verification_note(session)
        path, code = session.write_file.await_args.args
        self.assertRegex(path, r"^/tmp/ple-[0-9a-f]{24}\.py$")
        self.assertIn(path, note)
        self.assertEqual(code, Path(verify.__file__).read_bytes())
        self.assertIn("gaps", json.loads(note.split("<<'CHECK'\n")[1].splitlines()[0]))
        for exc in (TimeoutError(), OSError(), ValueError()):
            session.write_file.side_effect = exc
            self.assertEqual(await harness.verification_note(session), "")
        session.write_file.reset_mock()
        session.time_left = lambda: 299
        self.assertEqual(await harness.verification_note(session), "")
        session.time_left = lambda: None
        session.cancelled.set()
        self.assertEqual(await harness.verification_note(session), "")
        session.write_file.assert_not_called()


if __name__ == "__main__":
    unittest.main()
