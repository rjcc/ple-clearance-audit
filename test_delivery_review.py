"""Synthetic preflight tests. No benchmark inputs or outputs."""
import io
import tempfile
import unittest
import zipfile
from pathlib import Path
from openpyxl import Workbook
from package_guard import package, validate

def make(rows):
    buf = io.BytesIO()
    wb = Workbook()
    for row in rows:
        wb.active.append(row)
    wb.save(buf)
    return buf.getvalue()

def warnings(data, name="ledger.xlsx"):
    issues=[]
    validate(name, data, issues)
    return "\n".join(issues)

class ContentWarnings(unittest.TestCase):
    def test_three_advisories(self):
        data = make([["Asset", "Cost", "Rate", "Reason"]] + [[str(i), "32", "1.2"] for i in range(5)])
        report=warnings(data)
        for msg in ("headed columns D", "repeat the same values", "as text in columns B, C"):
            self.assertIn(msg,report)

    def test_independent_records(self):
        data=make([["Asset", "Cost", "Rate"]] + [[str(i), i, -i] for i in range(5)])
        self.assertEqual(warnings(data), "")

    def test_internal_empty_column(self):
        data=make([["Part", "Reason", "Amount"]] + [[str(i), None, i] for i in range(4)])
        self.assertIn("headed columns B",warnings(data))

    def test_zero_and_formulas_present(self):
        data=make([["Asset", "Quantity", "Charge"]] + [[str(i), 0, f"=B{i+2}*3"] for i in range(5)])
        self.assertEqual(warnings(data), "")

    def test_optional_fields_and_uniform_rows_still_archived(self):
        b = make([["Key", "Class", "Remark"]] + [[i, "common"] for i in range(8)])
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            z = root / "view.zip"
            (root / "tags.xlsx").write_bytes(b)
            result = package(root, z, ["tags.xlsx"], receipt=True)
            self.assertIn("tags.xlsx", result["review"])
            with zipfile.ZipFile(z) as saved:
                self.assertEqual(saved.read("tags.xlsx"), b)
            self.assertEqual(package(root,z,["tags.xlsx"]),{"tags.xlsx":len(b)})

    def test_matrix_language(self):
        text=b"No comparison available yet."
        self.assertIn("No digits", warnings(text, "Cost-Matrix.md"))
        self.assertFalse(warnings(text, "summary.md"))
        self.assertFalse(warnings(b"| Name | Option |\n| North | Yes |", "matrix.md"))

    def test_non_tabular_sheet(self):
        data = make([["Memo"]]+[[str(i), 0, 1] for i in range(5)])
        self.assertEqual(warnings(data),"")

    def test_no_inference_on_sample(self):
        data=make([["Entry", "Class", "Notes"]]+[[str(i), "new"] for i in range(513)])
        self.assertEqual(warnings(data),"")

    def test_different_nested_row_types(self):
        data=make([["Ref", "Type", "Units"]] + [[str(i), "A", i] for i in range(5)])
        self.assertNotIn("repeat", warnings(data))

    def test_inventory_returns_headers_only(self):
        import json,subprocess,sys
        from delivery_plan import SCAN
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            (root/"template.xlsx").write_bytes(make([["Location","Price","Totals"],["NOT_HEADER",9,"=2*B2"]]))
            (root/"broken.xlsx").write_bytes(b"bad")
            args=[sys.executable,"-I","-c",SCAN,str(root),str(root/"report.zip")]
            record=json.loads(subprocess.check_output(args+["pricing.xlsx"]))
            self.assertEqual(record["layouts"],[["template.xlsx","Sheet",{"A":"Location","B":"Price","C":"Totals"}]])
            self.assertNotIn("NOT_HEADER",str(record))
            self.assertEqual(json.loads(subprocess.check_output(args+["readme.md"]))["layouts"],[])
