"""Synthetic structural checks only. Run python3 -m unittest -v test_package_guard."""
import io
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

import package_guard as guard


def office_parts():
    return {"[Content_Types].xml": "<Types/>", "_rels/.rels": "<Relationships/>"}


def book():
    return {**office_parts(),
            "xl/workbook.xml": '<workbook xmlns:r="urn:r"><sheets><sheet name="A" '
                               'r:id="r1"/></sheets></workbook>',
            "xl/_rels/workbook.xml.rels": '<Relationships><Relationship Id="r1" '
                                         'Target="/xl/worksheets/sheet1.xml"/></Relationships>',
            "xl/worksheets/sheet1.xml": '<worksheet><sheetData><row><c><v>40</v></c></row>'
                                        '</sheetData></worksheet>'}


def zipped(parts):
    buf = io.BytesIO()
    with ZipFile(buf, "w") as z:
        for name, value in parts.items():
            z.writestr(name, value)
    return buf.getvalue()


class Packaging(unittest.TestCase):
    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        self.root = Path(home.name).resolve()
        self.stage = self.root / "drafts"
        self.stage.mkdir()
        self.out = self.root / "out" / "packet.zip"
        self.files = {"memo.md": b"# Findings\nThe sum is forty.",
                      "values.json": b'{"sum":40}',
                      "table.xlsx": zipped(book()),
                      "record.docx": zipped({**office_parts(), "word/document.xml":
                                            "<document><body><p><t>Sum 40</t></p></body></document>"}),
                      "spec.pdf": b"%PDF-1.7\nstartxref\n51\n%%EOF\n"}
        for k, v in self.files.items():
            (self.stage / k).write_bytes(v)
        (self.stage / "private.bak").write_text("unused")
        guard.package(self.stage, self.out, ["memo.md"])
        self.previous = self.out.read_bytes()

    def rejects(self, *names):
        with self.assertRaises((ValueError, OSError, guard.BadZipFile)):
            guard.package(self.stage, self.out, names)
        self.assertEqual(self.out.read_bytes(), self.previous)
        self.assertEqual(list(self.out.parent.iterdir()), [self.out])

    def test_only_listed_files_and_verified_sizes(self):
        sizes = guard.package(self.stage, self.out, self.files)
        self.assertEqual(sizes, {name: len(data) for name, data in self.files.items()})
        with ZipFile(self.out) as result:
            self.assertEqual(result.namelist(), list(self.files))
            self.assertIsNone(result.testzip())
            for name, data in self.files.items():
                self.assertEqual(result.read(name), data)

    def test_rejects_invalid_inventory(self):
        self.rejects()
        self.rejects("memo.md", "memo.md")
        self.rejects("memo.md", "MeMo.md")
        self.rejects("values.json", "absent.txt")
        for bad in ("", ".", "..", "../a", "x/a", "x\\a", "/a", "C:bad", "aux.txt",
                    "x\x00name", "a.", "a ", "x:ads", "x\uff0fa", "\uff0e\uff0e"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                guard.leaf(bad)

    def test_rejects_aliases(self):
        try:
            os.link(self.stage / "memo.md", self.stage / "alias.md")
            os.link(self.out, self.stage / "old.zip")
        except OSError:
            self.skipTest("local OS does not permit hard links")
        self.rejects("memo.md", "alias.md")
        self.rejects("old.zip")

    def test_symlink(self):
        try:
            (self.stage / "symlink.md").symlink_to(self.stage / "memo.md")
        except OSError:
            self.skipTest("local OS does not permit symlinks")
        self.rejects("symlink.md")

    def test_simulated_links_and_aliases(self):
        fake_link = os.stat_result((0o120777,) + (0,) * 9)
        source = (self.stage / "memo.md").lstat()
        with patch.object(Path, "lstat", return_value=fake_link):
            self.rejects("memo.md")
        with patch.object(Path, "lstat", return_value=source):
            self.rejects("memo.md", "other.md")
        with patch.object(Path, "samefile", return_value=True):
            self.rejects("memo.md")

    def test_missing_or_incomplete_contents(self):
        for name, bad in [("memo.md", b""), ("memo.md", b"# TODO"),
                          ("values.json", b'{"x": NaN}'), ("values.json", b"{}"),
                          ("values.json", b'"placeholder"'), ("values.json", b'{"x"'),
                          ("spec.pdf", b"%PDF-1.7"), ("spec.pdf", b"no PDF"),
                          ("record.docx", zipped(office_parts())),
                          ("record.docx", zipped({**office_parts(), "word/document.xml":
                                                  "<document><body/></document>"})),
                          ("table.xlsx", b"not zip")]:
            with self.subTest(name=name):
                (self.stage / name).write_bytes(bad)
                self.rejects(name)

    def test_incomplete_or_corrupted_workbook(self):
        link = ZipInfo("xl/bad-link")
        link.external_attr = 0o120777 << 16
        for data in [zipped({**book(), "xl/worksheets/sheet1.xml": "<worksheet/>"}),
                     zipped({**book(), "xl/workbook.xml": "<bad"}),
                     zipped({**book(), "xl/_rels/workbook.xml.rels": "<Relationships/>"}),
                     zipped({**book(), "../bad": "a"}),
                     zipped({**book(), "xl/Workbook.xml": "a"}),
                     zipped({**book(), link: "bad"}),
                     zipped(book()).replace(b">40<", b">41<")]:
            (self.stage / "table.xlsx").write_bytes(data)
            self.rejects("table.xlsx")

    def test_failure_during_reopen_leaves_old_archive(self):
        with patch.object(ZipFile, "read", return_value=b"damaged"):
            self.rejects("memo.md")

    def test_failed_rename_leaves_previous_archive(self):
        with patch.object(os, "replace", side_effect=OSError("in use")):
            self.rejects("memo.md")


if __name__ == "__main__":
    unittest.main()
