"""Checks for deploying the optional ZIP helper through the task relay."""
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import harness
import taskbridge


class PackageAdviceTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.data = Path(harness.HERE, "package_guard.py").read_bytes()
        self.t = SimpleNamespace(instruction="Produce a single report.ZIP.",
            time_left=lambda: 350, write_file=AsyncMock(return_value=len(self.data)),
            read_file=AsyncMock(return_value=self.data))

    async def test_no_archive(self):
        self.t.instruction = "Create memo.docx. See also appendix.zipped."
        self.assertEqual(await harness.package_guidance(self.t), "")
        self.t.write_file.assert_not_awaited()

    async def test_short_budget(self):
        self.t.time_left = lambda: 60
        self.assertNotIn("/tmp/", await harness.package_guidance(self.t))
        self.t.write_file.assert_not_awaited()

    async def test_roundtrip(self):
        advice = await harness.package_guidance(self.t)
        path, data = self.t.write_file.await_args.args
        self.assertEqual(data, self.data)
        self.assertRegex(path, r"^/tmp/pack_[0-9a-f]{16}\.py$")
        self.t.read_file.assert_awaited_once_with(path)
        self.assertIn("python3 " + path, advice)
        self.assertNotIn("report.ZIP", advice)

    async def test_relay_mismatch(self):
        self.t.read_file.return_value = self.data[::-1]
        self.assertNotIn("/tmp/", await harness.package_guidance(self.t))

    async def test_task_error(self):
        self.t.write_file.side_effect = taskbridge.TaskError("denied")
        self.assertNotIn("/tmp/", await harness.package_guidance(self.t))
        self.t.read_file.assert_not_awaited()

    async def test_cancellation_propagates(self):
        self.t.write_file.side_effect = taskbridge.Cancelled()
        with self.assertRaises(taskbridge.Cancelled):
            await harness.package_guidance(self.t)
