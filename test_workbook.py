"""Run python3 -B -m unittest -v test_workbook with openpyxl installed."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from openpyxl import Workbook, load_workbook
from workbook import run


class WorkbookTest(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.template = Path(d.name) / "original.xlsx"
        self.output = Path(d.name) / "result.xlsx"
        wb = Workbook()
        ws = wb.active
        ws.title = "Data"
        ws.append(["Code", "Price", "Total"])
        ws["U1"] = "outside"
        ws["C2"] = "=B2*2"
        ws["D2"] = "old"
        ws["A5"] = "outside"
        wb.create_sheet("Notes")["A1"] = "Remarks"
        wb.save(self.template)
        self.original = self.template.read_bytes()
        self.output.write_text("earlier invalid plain text")
        self.prev = self.output.read_bytes()
        self.args = dict(template=str(self.template), output=str(self.output),
                         start_row=2, rows=[["=1+2", 0, None, None, False],
                                            ["#N/A", 12.5]])

    def tearDown(self):
        self.assertEqual(self.original, self.template.read_bytes())

    def test_inspect_cli(self):
        cmd = [sys.executable, "-B", "-c", Path(__file__).with_name("workbook.py").read_text()]
        req = json.dumps({"template":str(self.template), "output":""})
        reply = json.loads(subprocess.check_output(cmd, input=req.encode()))
        self.assertEqual(reply["sheets"], ["Data", "Notes"])
        self.assertEqual(len(reply["headers"]), 4)
        self.assertEqual(reply["headers"][0], dict(A="Code", B="Price", C="Total"))

    def test_verified_replacement(self):
        result = run(self.args)
        self.assertEqual(result["verified"], 5)
        wb = load_workbook(self.output)
        self.assertEqual(wb["Notes"]["A1"].value, "Remarks")
        ws = wb.active
        self.assertEqual(ws["A2"].value, "=1+2")
        self.assertEqual(ws["A2"].data_type, "s")
        self.assertEqual(ws["A3"].data_type, "s")
        self.assertIs(ws["E2"].value, False)
        self.assertEqual(ws["B2"].value, 0)
        self.assertEqual(ws["C2"].value, "=B2*2")
        self.assertEqual(ws["D2"].value, "old")
        run(dict(self.args, rows=[["unit"]], sheet="Notes", start_column=3))
        self.assertEqual(load_workbook(self.output)["Notes"]["C2"].value, "unit")

    def test_default_and_named_sheets(self):
        for name in ("active","Active Sheet", "", "data", None):
            self.assertEqual(run(dict(self.args, sheet=name))["sheet"], "Data")
        with self.assertRaisesRegex(ValueError, "Choose from"):
            run(dict(self.args, sheet="Unknown"))
        self.assertEqual(run(dict(self.args, sheet="NOTES"))["sheet"], "Notes")

    def test_real_active_sheet_name_wins(self):
        book = load_workbook(self.template)
        book.create_sheet("Active")
        alt = self.output.parent / "other.xlsx"
        book.save(alt)
        self.assertEqual(run(dict(template=str(alt),sheet="active"))["sheet"],"Active")
        self.assertEqual(run(dict(template=str(alt)))["sheet"],"Data")

    def test_guards(self):
        for change in [dict(rows=[["one", 1, "bad"]]), dict(rows=[[None]]),
                       dict(rows=[[{}]]), dict(rows=[]), dict(rows=[[]]), dict(rows=["x"]),
                       dict(rows=[[float("inf")]]), dict(rows=[["a"*32768]]),
                       dict(output=""), dict(output=str(self.template)), dict(start_row=True),
                       dict(start_row=0), dict(start_column=16384), dict(start_column=0)]:
            with self.subTest(change=str(change)[:60]), self.assertRaises(ValueError):
                run(dict(self.args, **change))
            self.assertEqual(self.output.read_bytes(), self.prev)

    def test_readback_failure(self):
        with self.assertRaisesRegex(ValueError,"readback"):
            run(dict(self.args, rows=[[1234567890123456789]]))
        self.assertEqual(self.output.read_bytes(), self.prev)

    def test_replace_failure(self):
        with patch("workbook.os.replace", side_effect=OSError("blocked")):
            with self.assertRaises(OSError):
                run(self.args)
        self.assertEqual(self.output.read_bytes(), self.prev)
        self.assertEqual(len(list(self.output.parent.iterdir())), 2)

    def test_named_cells_readback(self):
        edits = [dict(address=k, value=v) for k,v in [("D6","=literal"),("a4",False),("F3",-12.5)]]
        result = run(dict(template=str(self.template), output=str(self.output), cells=edits))
        self.assertEqual(result["sample"], {"D6":"=literal","A4":False,"F3":-12.5})
        self.assertEqual(result["verified"], 3)
        book = load_workbook(self.output)
        self.assertEqual(book["Data"]["C2"].value, "=B2*2")
        self.assertEqual(book["Data"]["D6"].data_type, "s")
        self.assertEqual(book["Notes"]["A1"].value, "Remarks")

    def test_no_ranges_or_out_of_bounds(self):
        for addr in ("D0", "A01", "D1:E1", "Sheet!C1", "XFE1", "A1048577", "$B$7", "C2", None):
            with self.subTest(addr=addr), self.assertRaises(ValueError):
                run(dict(template=str(self.template), output=str(self.output),
                         cells=[dict(address=addr, value=4)]))
            self.assertEqual(self.output.read_bytes(), self.prev)

    def test_duplicate_or_missing_edits(self):
        edit = dict(address="X3", value=0)
        for edits in ([], {}, [edit,dict(edit,address="x3")], [dict(edit,value=None)],
                      [dict(address="A4")], [dict(edit, typo=True)]):
            with self.assertRaises(ValueError):
                run(dict(template=str(self.template), output=str(self.output), cells=edits))
        with self.assertRaises(ValueError):
            run(dict(self.args,cells=[edit]))
        with self.assertRaises(ValueError):
            run(dict(template=str(self.template), cells=[edit]))
        self.assertEqual(self.output.read_bytes(), self.prev)

    def test_sample_limit(self):
        self.assertEqual(len(run(dict(self.args, rows=[list(range(12))], start_row=8))["sample"]), 8)


if __name__ == "__main__":
    unittest.main()
