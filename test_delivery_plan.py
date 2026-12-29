"""Synthetic delivery checks. No reference task inputs."""
import asyncio, json, os, shlex, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import AsyncMock
from openpyxl import Workbook, load_workbook
from workbook import run
from delivery_plan import inventory, prepare, rescue
from package_guard import package

spec = ("Exactly these three files at the archive root:\n"
        "1. **\x60notes.md\x60** required\n2. **\x60totals.json\x60** required\n3. **\x60table.xlsx\x60** required")
class Isolated:
    def __init__(self,folder):
        self.workdir=str(folder)
        self.root=folder/'unit 1'
        self.root.mkdir()
        self.archive=self.root/'out'/'result.zip'
        self.instruction=f"You are working in \x60{self.root}\x60. Write the final deliverable to \x60{self.archive}\x60.\n"+spec
    def time_left(self): return 500
    async def exec(self,command,timeout_sec):
        # Tests use only fixed synthetic commands in an isolated temporary folder.
        p=subprocess.run(command,cwd=self.workdir,shell=True,capture_output=True,text=True,timeout=timeout_sec)
        return dict(exit_code=p.returncode, output=p.stdout, timed_out=False,truncated=False)

class Delivery(unittest.IsolatedAsyncioTestCase):
    def test_list(self):
        self.assertEqual(inventory(spec),['notes.md','totals.json','table.xlsx'])
        for text in [spec.replace('three','four'),spec.replace('notes.md','../a'),spec.replace('table.xlsx','notes.md'),spec+spec,spec.replace('3.','4.')]:
            self.assertEqual(inventory(text),[])
    def test_exclusive(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t).resolve()
            (p/'memo.md').write_text('A current memo.')
            dest=p/'report.zip'
            package(p,dest,['memo.md'],exclusive=True)
            before=dest.read_bytes()
            (p/'memo.md').write_text('A different memo.')
            with self.assertRaises(FileExistsError):
                package(p,dest,['memo.md'],exclusive=True)
            self.assertEqual(before,dest.read_bytes())
    @unittest.skipUnless(os.name=='posix','uses the task Linux shell')
    async def test_verified_rescue(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t).resolve()
            s=Isolated(p)
            template=s.root/'Grid.xlsx'
            book=Workbook()
            book.active.append(['Item','Units'])
            book.save(template)
            root,dest,names,note=await prepare(s)
            self.assertEqual(root,str(s.root))
            self.assertIn('Grid.xlsx',note)
            self.assertEqual(dest,str(s.archive))
            self.assertEqual(names,inventory(spec))
            folder=s.archive.parent
            folder.mkdir()
            (folder/'notes.md').write_text('Net is 19.')
            (folder/'totals.json').write_text('{"total":19}')
            self.assertFalse(await rescue(s,dest,names))
            (folder/'table.xlsx').write_text('Unit\\tCount')
            self.assertFalse(await rescue(s,dest,names))
            self.assertFalse(s.archive.exists())
            result=run(dict(template=str(template),output=str(folder/'table.xlsx'),start_row=2,rows=[['net',19]]))
            self.assertEqual(result['verified'],2)
            self.assertEqual((await prepare(s))[2],[])
            self.assertTrue(await rescue(s,dest,names))
            data=s.archive.read_bytes()
            with zipfile.ZipFile(s.archive) as z:
                self.assertEqual(z.namelist(),names)
                self.assertIsNone(z.testzip())
                for name in names: self.assertEqual(z.read(name),(folder/name).read_bytes())
            self.assertFalse(await rescue(s,dest,names))
            self.assertEqual(data,s.archive.read_bytes())
    async def test_budget(self):
        class Session:
            time_left=lambda self:12
            exec=AsyncMock()
        self.assertFalse(await rescue(Session(),'/tmp/demo.zip',['a.txt']))
        Session.exec.assert_not_called()
