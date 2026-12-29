"""Offline CLI checks with synthetic documents only."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZIP_DEFLATED, ZipFile


CODE = Path(__file__).with_name("document_read.py").read_text(encoding="utf-8")


def tiny_pdf(texts):
    """Generate a real PDF 1.4 with standard Helvetica, offsets and an xref table."""
    pdf = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    kids = b" ".join(f"{4+2*i} 0 R".encode() for i in range(len(texts)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [" + kids + b"] /Count " + str(len(texts)).encode() + b" >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    for i, text in enumerate(texts):
        stream = f"BT /F1 12 Tf 36 720 Td ({text}) Tj ET\n".encode("ascii")
        objects += [
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 3 0 R >> >> /Contents "
            + str(5+2*i).encode() + b" 0 R >>",
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"endstream",
        ]
    offsets = []
    for i, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf += f"{i} 0 obj\n".encode() + obj + b"\nendobj\n"
    xref = len(pdf)
    pdf += f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        pdf += f"{off:010} 00000 n \n".encode()
    pdf += f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(pdf)


class DocumentPreview(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()

    def cli(self, *args, success=True):
        p = subprocess.run([sys.executable, "-I", "-c", CODE, *map(str, args)],
                           capture_output=True, timeout=20, cwd=self.root)
        self.assertEqual(p.returncode, 0 if success else 1, (p.stdout[:150],p.stderr[:150]))
        self.assertLess(len(p.stdout), 7000)
        self.assertFalse(p.stderr, p.stderr[:150])
        text = p.stdout.decode("utf-8", errors="strict")
        self.assertTrue(text.strip())
        self.assertTrue(all(c.isprintable() or c == "\n" for c in text))
        self.assertNotIn("Traceback", text)
        return text

    def word(self, content):
        path = self.root / "owner's file.docx"
        with ZipFile(path, "w", ZIP_DEFLATED) as archive:
            archive.writestr("word/document.xml",
                '<w:document xmlns:w="urn:word"><w:body>' + content + '</w:body></w:document>')
        return path

    def test_pdf_pages(self):
        path = self.root / "Rate PDF.PDF"
        path.write_bytes(tiny_pdf(["Base charge 17.25", "Rebate 2.10"]))
        text = self.cli(path)
        self.assertIn("[Page 1]\nBase charge 17.25", text)
        self.assertIn("[Page 2]\nRebate 2.10", text)
        self.assertIn("Inspect specific pages", text)
        self.assertNotIn("%PDF", text)

    def test_pdf_page_limit(self):
        path = self.root / "many.pdf"
        path.write_bytes(tiny_pdf([f"Receipt {i}" for i in range(1, 10)]))
        text = self.cli(path)
        self.assertIn("Receipt 1", text)
        self.assertNotIn("Receipt 9", text)
        self.assertIn("were omitted", text)

    def test_docx_preserve_runs_and_filter_controls(self):
        doc = self.word("<w:p><w:r><w:t>Cap</w:t></w:r><w:r><w:t>acity 80\u202e kW</w:t></w:r></w:p>"
                        "<w:tbl><w:tr><w:tc><w:p><w:r><w:t>Meter Δ1\tready</w:t></w:r></w:p></w:tc></w:tr></w:tbl>")
        text = self.cli(doc)
        self.assertIn("Paragraph 1  Capacity 80 kW", text)
        self.assertIn("Paragraph 2  Meter Δ1 ready", text)
        self.assertNotIn("PK\x03", text)

    def test_utf8_byte_limit(self):
        doc = self.word("<w:p><w:r><w:t>Start " + "測試" * 4000 + "</w:t></w:r></w:p>")
        text = self.cli(doc)
        self.assertIn("Start 測試", text)
        self.assertIn("were omitted", text)
        self.assertGreater(len(text.encode()), 5000)

    def test_xlsx_labels_formulas_and_omissions(self):
        from openpyxl import Workbook
        doc = self.root / "pricing.xlsx"
        wb = Workbook()
        wb.active.title = "Cost"
        wb.active.append(["Line", "Value", "Audit"])
        wb.active.append(["Refund", -4, "=B2*3"])
        wb.active["A15"] = "Below preview"
        wb.create_sheet("Notes")["A1"] = "Read net usage"
        wb.save(doc)
        text = self.cli(doc)
        for token in ("[Sheet Cost]", "B2=-4", "C2==B2*3", "[Sheet Notes]", "A1=Read net usage", "were omitted"):
            self.assertIn(token, text)
        self.assertNotIn("Below preview", text)

    def test_reject_invalid_inputs(self):
        invalid = self.root / "broken.xlsx"
        invalid.write_bytes(b"PRIVATE_TEST_MARKER\x00\xff")
        for args in [(), (invalid, invalid), ("broken.xlsx",), (self.root/".."/"absent.pdf",),
                     (self.root/"sample.exe",), (invalid,)]:
            with self.subTest(args=args):
                self.assertNotIn("PRIVATE_TEST_MARKER", self.cli(*args, success=False))

    def test_large_files(self):
        path = self.root / "large.pdf"
        with path.open("wb") as f:
            f.truncate(45_000_001)
        self.assertIn("45 MB", self.cli(path, success=False))

    def test_compressed_oversized_xml(self):
        doc = self.word("x" * 8_000_001)
        self.assertIn("XML exceeds", self.cli(doc, success=False))

    @unittest.skipIf(os.name == "nt", "Windows may require extra link privileges")
    def test_link_rejection(self):
        link = self.root / "link.docx"
        link.symlink_to(self.word("<w:p><w:t>ignore</w:t></w:p>"))
        self.assertIn("without links", self.cli(link, success=False))
