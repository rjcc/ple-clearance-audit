"""Exercise the full automatic-draft receipt to refresh path without any model."""
import asyncio
from pathlib import Path
import io
import shlex
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile
from openpyxl import Workbook
from unittest.mock import patch
import archive_review
from delivery_plan import reconcile
from package_guard import package

class Client:
    def time_left(self):
        return 300
    async def exec(self, command, timeout_sec):
        args=shlex.split(command)
        p=subprocess.run([sys.executable,*args[1:]],capture_output=True,text=True,timeout=timeout_sec)
        if p.returncode:
            raise AssertionError(p.stderr[:240])
        return dict(exit_code=p.returncode,output=p.stdout)

class Reconcile(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name).resolve()
        self.names=["ledger.xlsx","summary.md","total.json"]
        self.book=self.root/self.names[0]
        self.output=self.root/"archive.zip"
        self.note=self.root/self.names[1]
        self.receipt=self.root/"receipt"
        self.note.write_text("Ledger checked.")
        (self.root/self.names[2]).write_text('{"records":5}')
        def write(data):
            wb=Workbook()
            wb.active.append(["meter","flow","units"])
            for row in data:
                wb.active.append(row)
            wb.save(self.book)
        write([[str(j),0,None] for j in range(5)])
        meta=package(self.root,self.output,self.names,exclusive=True,receipt=True)
        self.assertIn("ledger.xlsx",meta["review"])
        self.receipt.write_text(meta["draft_sha256"])
        self.original=self.output.read_bytes()
        write([[str(j),j,"litres"] for j in range(5)])
    def check(self):
        return asyncio.run(reconcile(Client(),str(self.output),self.names,self.receipt))
    def test_fix_after_first_automatic_zip(self):
        self.assertEqual(self.check(),"refreshed")
        self.assertNotEqual(self.original,self.output.read_bytes())
        with ZipFile(self.output) as f:
            self.assertEqual(f.namelist(),self.names)
            self.assertEqual(f.read(self.names[0]),self.book.read_bytes())
            self.assertEqual(f.read(self.names[1]),self.note.read_bytes())
        self.assertEqual(self.check(),"changed")
    def test_skip_independent_repack(self):
        self.note.write_text("Separate revision.")
        package(self.root,self.output,self.names)
        user_copy=self.output.read_bytes()
        self.assertEqual(self.check(),"changed")
        self.assertEqual(self.output.read_bytes(),user_copy)
    def test_missing_malformed_and_expired_receipts(self):
        self.receipt.unlink()
        self.assertEqual(self.check(),"unrecorded")
        self.receipt.write_text("a"*63+"x")
        self.assertEqual(self.check(),"unrecorded")
        self.receipt.write_text("a"*64)
        self.assertEqual(self.check(),"changed")
        with patch.object(Client,"time_left",return_value=5):
            self.assertEqual(self.check(),"skipped")
        self.assertEqual(self.output.read_bytes(),self.original)
    def test_concurrent_staging_edit_retains_old_copy(self):
        def changed(*args,**kwargs):
            self.note.write_text("Changed during refresh.")
            return package(*args,**kwargs)
        with patch.object(archive_review,"package",side_effect=changed):
            result=archive_review.refresh(self.output,self.names,self.receipt.read_text())
        self.assertEqual(result,"changed")
        self.assertEqual(self.output.read_bytes(),self.original)

    def test_no_archive_lists_missing_and_rejected_members_only(self):
        from delivery_plan import audit
        self.output.unlink()
        self.book.unlink()
        (self.root/self.names[2]).write_text("bad JSON")
        state=asyncio.run(audit(Client(),str(self.output),self.names))
        self.assertTrue(state["incomplete"])
        self.assertEqual(state["review"],{"ledger.xlsx":"missing or empty","total.json":"invalid file format"})
        self.assertFalse(self.output.exists())
    def test_an_existing_archive_is_never_missing(self):
        self.assertEqual(archive_review.missing_inventory(self.output,self.names),{})
        self.output.write_bytes(b"manually replaced")
        self.assertEqual(archive_review.missing_inventory(self.output,self.names),{})
