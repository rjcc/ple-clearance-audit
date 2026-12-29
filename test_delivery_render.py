"""Exercise archive rendering using generated, local templates only."""
from copy import deepcopy
from io import BytesIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from openpyxl import Workbook, load_workbook
from tabular_render import render


class ReportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.dest = self.root / "result.zip"
        self.template = self.root / "forms" / "blank.xlsx"
        self.template.parent.mkdir()
        self.names = ["summary.json", "table.xlsx", "matrix.md"]
        self.spec = dict(template="forms/blank.xlsx", sheet_file="table.xlsx",
                         json_file="summary.json", matrix_file="matrix.md",
                         headers=["Item", "Amount", "Valid"],
                         rows=[["A|B", 0, False], ["007", -1.25, True]],
                         totals={"Total \u20ac": -1.25, "zero": 0},
                         citation="Reference, page 4", comparisons=["0 >= 2", "-1.25 < 3"])
        self.book = Workbook()
        self.book.active["A1"] = "Instructions"
        self.book.active["B3"] = "=2+3"
        self.sheet = self.book.create_sheet("Data")
        self.sheet.append(self.spec["headers"])
        self.sheet["B2"].number_format = "0.00"
        self.book.save(self.template)
        self.addCleanup(self.book.close)

    def test_flat_archive_exact_data_and_preserved_template(self):
        original = self.template.read_bytes()
        sizes = render(self.root, self.dest, self.names, self.spec)
        self.assertEqual(self.template.read_bytes(), original)
        with ZipFile(self.dest) as z:
            self.assertEqual(z.namelist(), self.names)
            self.assertEqual(sizes, {n: len(z.read(n)) for n in self.names})
            text = z.read("summary.json").decode("utf-8")
            self.assertIn("\u20ac", text)
            self.assertEqual(json.loads(text), self.spec["totals"])
            md = z.read("matrix.md").decode("utf-8")
            self.assertIn(self.spec["citation"], md)
            self.assertEqual([s for s in md.splitlines() if s.startswith("|")], [
                "| Item | Amount | Valid | Comparison |", "| --- | --- | --- | --- |",
                "| A\\|B | 0 | False | 0 >= 2 |", "| 007 | -1.25 | True | -1.25 < 3 |"])
            book = load_workbook(BytesIO(z.read("table.xlsx")))
            self.addCleanup(book.close)
            self.assertEqual(book["Sheet"]["B3"].value, "=2+3")
            self.assertEqual(book["Data"]["B2"].number_format, "0.00")
            self.assertEqual([list(row) for row in book["Data"].values],
                             [self.spec["headers"], *self.spec["rows"]])

    def invalid(self, **updates):
        spec = deepcopy(self.spec)
        spec.update(updates)
        with self.assertRaises((ValueError, OSError)):
            render(self.root, self.dest, self.names, spec)
        self.assertFalse(self.dest.exists())

    def test_malformed_fields_and_cells(self):
        for value in [None, "", " ", [], {"a": 0}, "=2+2", " =2", "#REF!", float("nan"),
                      float("inf"), "\x1b[2J", "x" * 32768]:
            with self.subTest(value_type=type(value)):
                self.invalid(rows=[["Item", value, False]], comparisons=["1 vs 2"])
        for updates in [dict(rows=[]), dict(rows=[["A"], ["B"]]), dict(totals={}),
                        dict(citation="x\n| extra |"), dict(comparisons=["only one"]),
                        dict(unexpected=True), dict(headers=["Amount", "Item", "Valid"])]:
            self.invalid(**updates)
        for value in [True, "12", None, float("nan"), float("-inf")]:
            self.invalid(totals={"sum": value})

    def test_existing_and_ambiguous_tables(self):
        self.sheet["Z24"] = 0
        self.book.save(self.template)
        self.invalid()
        self.sheet["Z24"] = None
        self.book.create_sheet("Other").append(self.spec["headers"])
        self.book.save(self.template)
        self.invalid()

    def test_archive_collision_and_paths(self):
        for path in ["../blank.xlsx", str(self.template), "forms/../forms/blank.xlsx",
                     "forms\\blank.xlsx", "forms/blank.xlsx:stream", "forms/blank.xlsm"]:
            self.invalid(template=path)
        self.invalid(matrix_file="../matrix.md")
        for names in [self.names[:-1], self.names + ["extra.txt"],
                      ["summary.json", "SUMMARY.json", "table.xlsx"]]:
            with self.assertRaises(ValueError):
                render(self.root, self.dest, names, self.spec)
        self.dest.write_bytes(b"existing")
        with self.assertRaises((ValueError, FileExistsError)):
            render(self.root, self.dest, self.names, self.spec)
        self.assertEqual(self.dest.read_bytes(), b"existing")

    def test_readback_rejects_changed_types(self):
        self.sheet["B2"].number_format = "yyyy-mm-dd"
        self.book.save(self.template)
        self.invalid()

    @unittest.skipIf(os.name == "nt", "Windows may require symlink privileges")
    def test_refuse_links(self):
        (self.root / "alias").symlink_to(self.template.parent, target_is_directory=True)
        self.invalid(template="alias/blank.xlsx")
        target = self.root / "absent.zip"
        self.dest.symlink_to(target)
        self.invalid()
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
