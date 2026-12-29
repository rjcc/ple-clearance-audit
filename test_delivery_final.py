"""No completion claim for missing or broken ZIPs. Grouped checks use invented readings."""
import asyncio
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from package_guard import package
from delivery_plan import finish,group_keys,aggregate

class Relay:
    instruction="Calculate total size per (depot, asset) in the measurements."
    def time_left(self):
        return 300
    async def exec(self,command,timeout_sec):
        args=shlex.split(command)
        cp=subprocess.run([sys.executable,*args[1:]],capture_output=True,text=True,timeout=timeout_sec)
        return dict(exit_code=cp.returncode,output=cp.stdout)

class FinalCheck(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.dest=self.root/"out"/"final.zip"
        self.names=["record.json","summary.md"]
        for n,v in zip(self.names,['{"size":5}',"The size is 5."]):
            (self.root/n).write_text(v)
        self.client=Relay()
    def call(self):
        return asyncio.run(finish(self.client,str(self.dest),self.names,"done"))
    def test_absent_after_success_reply(self):
        self.assertIn("Incomplete delivery",self.call())
        self.assertFalse(self.dest.exists())
    def test_broken(self):
        self.dest.parent.mkdir()
        self.dest.write_text("empty")
        self.assertIn("Incomplete verification",self.call())
        self.assertEqual(self.dest.read_text(),"empty")
    def test_readback_and_mismatch(self):
        package(self.root,self.dest,self.names)
        self.assertEqual(self.call(),"done")
        self.names.append("more.txt")
        self.assertIn("Incomplete verification",self.call())
    def test_time_reserve(self):
        with patch.object(Relay,"time_left",return_value=8):
            self.assertIn("Incomplete verification",self.call())
    def test_nonarchive(self):
        self.assertEqual(asyncio.run(finish(self.client,"",[],"unchanged")),"unchanged")
    def test_recognize_only_explicit_grouping(self):
        self.assertEqual(group_keys(self.client.instruction),["depot","asset"])
        self.assertEqual(group_keys("Net per (`Dept`, site code)"),["Dept","site code"])
        for q in ["per (account, area)", "sum by (id,id)", "sum by (../bad)", "net by (a) and by (b)"]:
            self.assertEqual(group_keys(q),[])
    def test_total_includes_signed_corrections(self):
        import json
        (self.root/"data.csv").write_text("# note\ndepot,asset,size\nA,01,8\nA,01,-3\nA,02,-5\n")
        result=json.loads(asyncio.run(aggregate(self.client,str(self.root),str(self.dest))))
        self.assertEqual(result["totals"],{"size":"0"})
        self.assertEqual({tuple(g["id"]):g["sums"]["size"] for g in result["groups"]},
                         {("A","01"):"5", ("A","02"):"-5"})

    def test_only_unique_terminal_literal(self):
        from delivery_plan import literal_ack
        self.assertEqual(literal_ack("Check every item. Reply with exactly the word Sent_35."),"Sent_35")
        self.assertEqual(literal_ack("Reply with exactly the word ACK"),"ACK")
        for s in ["Do not reply with exactly the word ACK.", "Reply with exactly the word ACK. Then continue.",
                  "Reply with exactly the word A. Reply with exactly the word B.",
                  "Reply with exactly the word <link>.", "Perform the required task."]:
            self.assertEqual(literal_ack(s),"")
