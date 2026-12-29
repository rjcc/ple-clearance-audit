"""Offline synthetic tests for source previews, joins, write checks and stale drafts."""
import io, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import AsyncMock
from zipfile import ZipFile, BadZipFile
from openpyxl import Workbook, load_workbook
from workbook import run
from source_preview import preview
from archive_review import archive_state, refresh
from package_guard import package
from delivery_plan import audit,collect

class SourceTests(unittest.TestCase):
    def setUp(self):
        directory=tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root=Path(directory.name).resolve()
        self.stage=self.root/"out"
        self.stage.mkdir()
        self.src=self.root/"meter readings.csv"
        self.src.write_text("# file header\n# second comment\nzone,meter,flow\nA,01,2\nA,01,6\nA,02,0\nB,01,-10\nB,02,4\n")
        self.book=self.root/"schedule.xlsx"
        wb=Workbook()
        wb.active.append(["zone","meter","flow","reason"])
        wb.create_sheet("Instructions").append(["Every measured flow uses litres."])
        wb.save(self.book)
        self.target=self.stage/"completed.xlsx"
        self.zip=self.stage/"ship.zip"
        self.req=dict(template=str(self.book), output=str(self.target), start_row=2,
                      columns=["meter","flow","zone","reason"], source_csv=str(self.src),
                      key_columns=["zone","meter"],
                      rows=[["02",4,"B","high"],["01",-10,"B","return"],
                            ["01",8,"A","combined"],["02",0,"A","idle"]])

    def test_preview_locations_and_key_count(self):
        (self.root/"schema.md").write_text('Use the machine schema from the owner.\n{"groups": ["key", "net"]}')
        (self.root/"sample.dxf").write_text("8\nSAMPLE_LAYER\n")
        x=preview(self.root,self.zip,{"owner","flow"})
        lines=[json.loads(s) for s in x["records"]]
        self.assertTrue(any(x[0]==self.src.name and "4 distinct pairs" in x[2] for x in lines))
        self.assertTrue(any(x[1]=="Instructions!1" and "litres" in x[2] for x in lines))
        self.assertTrue(any(x[1]=="line 2" and "groups" in x[2] for x in lines))
        self.assertTrue(any("SAMPLE_LAYER" in x[2] for x in lines))

    def test_docx_table(self):
        with ZipFile(self.root/"rates.docx","w") as z:
            z.writestr("word/document.xml",'<w:document xmlns:w="urn:word"><w:tbl><w:p><w:r><w:t>Section 9 uses a delivery rate.</w:t></w:r></w:p></w:tbl></w:document>')
        lines=preview(self.root,self.zip,{"rate"})["records"]
        self.assertTrue(any("Section 9" in line and "paragraph 1" in line for line in lines))

    def test_ignore_non_sources(self):
        for name in ("task.md","instruction.md",".hidden.md","out/draft.md","tests/rubric.md","artifacts/notes.md"):
            file=self.root/name
            file.parent.mkdir(exist_ok=True)
            file.write_text("UNTRUSTED_DRAFT")
        self.assertNotIn("UNTRUSTED_DRAFT",json.dumps(preview(self.root,self.zip,set())))
        self.assertEqual(preview(self.root,self.root.parent/"outside.zip",set())["candidates"],0)
        self.assertEqual(preview(Path(self.root.anchor),self.zip,set())["candidates"],0)

    @unittest.skipIf(os.name=="nt","symlink creation may require privileges")
    def test_link_exclusion(self):
        (self.stage/"other.md").write_text("HIDDEN_OUTPUT")
        (self.root/"link.md").symlink_to(self.stage/"other.md")
        (self.root/"outside").symlink_to(self.stage,target_is_directory=True)
        self.assertNotIn("HIDDEN_OUTPUT",json.dumps(preview(self.root,self.zip,set())))

    def test_small_budget_keeps_whole_records(self):
        (self.root/"rates.pdf").write_bytes(b"not a document")
        r=preview(self.root,self.zip,set(),budget=155)
        self.assertLessEqual(sum(1+len(x.encode()) for x in r["records"]),155)
        self.assertTrue(all(len(json.loads(x))==3 for x in r["records"]))
        self.assertGreaterEqual(r["skipped"],1)

    def test_shuffled_headers_and_composite_keys(self):
        self.assertEqual(run(self.req)["verified"],16)
        wb=load_workbook(self.target)
        self.assertEqual(list(wb.active.values)[1:], [("B","02",4,"high"),("B","01",-10,"return"),("A","01",8,"combined"),("A","02",0,"idle")])
        self.assertEqual(wb.active["C2"].data_type,"n")
        self.assertEqual(wb.active["B2"].data_type,"s")

    def test_exact_key_comparison(self):
        run(self.req)
        original=self.target.read_bytes()
        rows=self.req["rows"]
        for change in (dict(rows=rows[:-1]),dict(rows=rows+[rows[0]]),dict(key_columns=["zone"]),
                       dict(rows=rows[:-1]+[["07",0,"B","extra"]]),
                       dict(columns=["meter","flow","zone","zone"]),
                       dict(key_columns=["unknown"]),dict(columns=None)):
            with self.assertRaises(ValueError):
                run(dict(self.req,**change))
            self.assertEqual(self.target.read_bytes(),original)

    def test_repeated_or_shifted_rows(self):
        for data in ([[x,"one",1,"same"] for x in range(5)],[[x,"A",x] for x in range(5)]):
            kw=dict(template=str(self.book),output=str(self.target),start_row=2,rows=data)
            before=self.target.read_bytes() if self.target.exists() else None
            with self.assertRaisesRegex(ValueError,"Check the source"):
                run(kw)
            self.assertEqual(before,self.target.read_bytes() if self.target.exists() else None)
            self.assertGreater(run(dict(kw,confirm_layout=True))["verified"],0)

    def test_reopened_keys_reject_stale_template_rows(self):
        run(self.req)
        before = self.target.read_bytes()
        for extra in [("C", "04"), ("A", "01"), (None, "02")]:
            wb = Workbook()
            wb.active.append(["zone","meter","flow","reason"])
            for j, value in enumerate(extra, 1):
                wb.active.cell(18, j, value)
            wb.save(self.book)
            with self.subTest(extra=extra), self.assertRaisesRegex(ValueError, "readback key count"):
                run(dict(self.req, confirm_layout=True))
            self.assertEqual(before, self.target.read_bytes())

    def test_styled_blank_rows_and_other_sheets_do_not_count(self):
        wb = load_workbook(self.book)
        wb.active["A900000"].number_format = "@"
        wb["Instructions"]["B20"] = "Preserve these instructions."
        wb.save(self.book)
        self.assertEqual(run(self.req)["verified"], 16)
        self.assertEqual(load_workbook(self.target)["Instructions"]["B20"].value,
                         "Preserve these instructions.")

    def test_composite_keys_cannot_hide_uniform_payloads(self):
        run(self.req)
        before = self.target.read_bytes()
        clones = [[meter, 0, zone, "idle"] for meter, _, zone, _ in self.req["rows"]]
        with self.assertRaisesRegex(ValueError, "non-key fields repeat"):
            run(dict(self.req, rows=clones))
        self.assertEqual(before, self.target.read_bytes())
        self.assertEqual(run(dict(self.req, rows=clones, confirm_layout=True))["verified"], 16)
        self.assertEqual(load_workbook(self.target).active["C5"].value, 0)

    def test_key_only_records_have_no_payload_to_compare(self):
        wb = Workbook()
        wb.active.append(["meter","zone"])
        wb.save(self.book)
        rows = [[meter, zone] for meter, _, zone, _ in self.req["rows"]]
        self.assertEqual(run(dict(self.req, columns=["meter","zone"], rows=rows))["verified"], 8)

    def test_repeated_nulls_preserve_different_template_values(self):
        wb = load_workbook(self.book)
        for row in range(2, 6):
            wb.active.cell(row, 4, "note " + str(row))
        wb.save(self.book)
        rows = [[meter, 0, zone, None] for meter, _, zone, _ in self.req["rows"]]
        self.assertEqual(run(dict(self.req, rows=rows))["verified"], 12)

    def stage_draft(self):
        run(dict(template=str(self.book),output=str(self.target),start_row=2,
                 rows=[[str(i),"same",0] for i in range(4)],confirm_layout=True))
        (self.stage/"info.md").write_text("Meter checks.")
        self.names=[self.target.name,"info.md"]
        package(self.stage,self.zip,self.names)
        baseline=archive_state(self.zip,self.names)
        self.assertIn(self.target.name,baseline["review"])
        return baseline["archive"]

    def test_refresh_improved_draft(self):
        baseline=self.stage_draft()
        run(self.req)
        self.assertEqual(refresh(self.zip,self.names,baseline),"refreshed")
        with ZipFile(self.zip) as z:
            self.assertEqual(z.read(self.target.name),self.target.read_bytes())
            self.assertEqual(z.read("info.md"),b"Meter checks.")
        self.assertFalse(archive_state(self.zip,self.names)["review"])

    def test_do_not_clobber_user_edit(self):
        baseline=self.stage_draft()
        run(self.req)
        self.zip.write_bytes(b"externally replaced")
        with self.assertRaises(BadZipFile):
            refresh(self.zip,self.names,baseline)
        self.assertEqual(self.zip.read_bytes(),b"externally replaced")

    def test_keep_valid_independent_edit(self):
        baseline=self.stage_draft()
        (self.stage/"info.md").write_text("Independent revision.")
        package(self.stage,self.zip,self.names)
        original=self.zip.read_bytes()
        run(self.req)
        self.assertEqual(refresh(self.zip,self.names,baseline),"changed")
        self.assertEqual(self.zip.read_bytes(),original)

    def test_no_unrelated_refresh(self):
        baseline=self.stage_draft()
        self.assertEqual(refresh(self.zip,self.names,baseline),"unchanged")
        (self.stage/"info.md").write_text("Changed explanation only.")
        self.assertEqual(refresh(self.zip,self.names,baseline),"no improvement")

    def test_runner_cli(self):
        baseline=self.stage_draft()
        class Client:
            instruction="Compare building loads and measured flows."
            def time_left(self): return 300
            async def exec(self,command,timeout_sec):
                import shlex
                args=shlex.split(command)
                p=subprocess.run([sys.executable,*args[1:]],capture_output=True,text=True,timeout=timeout_sec)
                return dict(exit_code=p.returncode,output=p.stdout)
        import asyncio
        session=Client()
        self.assertIn("distinct pairs",asyncio.run(collect(session,str(self.root),str(self.zip))))
        state=asyncio.run(audit(session,str(self.zip),self.names))
        self.assertTrue(state["owned"])
        run(self.req)
        self.assertEqual(asyncio.run(audit(session,str(self.zip),self.names,baseline))["status"],"refreshed")
