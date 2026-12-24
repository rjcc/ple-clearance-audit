"""Offline tests of Pi's event stream handling, independent of a model server."""

import json
import os
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, patch

with patch.dict(sys.modules, {"taskbridge": SimpleNamespace()}):
    import harness


class HandoffTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.session = SimpleNamespace(final_message="", usage=AsyncMock(), log=AsyncMock())
        self.run = harness.Run(self.session, "test-model")

    async def emit(self, text="", reason="stop", tool=False):
        parts = [{"type": "text", "text": text}]
        if tool:
            parts.append({"type": "toolCall", "name": "read"})
        event = {"type": "message_end", "message": {
            "role": "assistant", "content": parts, "stopReason": reason,
            "usage": {"input": 2, "cacheRead": 4, "cacheWrite": 1, "output": 3}}}
        await self.run.on_line(json.dumps(event).encode())

    async def test_completed_answer_survives_interruptions(self):
        await self.emit("Checked 3 panels.")
        for reason in ("toolUse", "error", "aborted", "length"):
            await self.emit("I am checking a new panel.", reason)
            self.assertEqual(self.session.final_message, "Checked 3 panels.")
        await self.emit("more work follows", tool=True)
        self.assertEqual(self.session.final_message, "Checked 3 panels.")
        self.assertEqual(self.session.usage.await_count, 6)
        self.session.usage.assert_awaited_with(
            "test-model", input_tokens=7, output_tokens=3, cache_read_tokens=4)

    async def test_checkpoint_survives_until_replaced(self):
        await self.emit("[CHECKPOINT] first result", "toolUse", True)
        await self.emit("I am reading", "toolUse", True)
        await self.emit("[CHECKPOINT] incomplete", "length")
        await self.emit("[CHECKPOINT] ", "toolUse", True)
        self.assertEqual(self.session.final_message, "Last checkpoint before interruption:\nfirst result")
        await self.emit("[CHECKPOINT] second result", "toolUse", True)
        self.assertTrue(self.session.final_message.endswith("second result"))
        await self.emit("42")
        self.assertEqual(self.session.final_message, "42")

    async def test_no_claim_of_completion_on_progress(self):
        await self.run.on_line(b"invalid json")
        await self.emit("discard this", "error")
        self.assertEqual(self.session.final_message, "")
        await self.emit("reading", "toolUse", True)
        self.assertIn("Incomplete work", self.session.final_message)
        await self.emit("", "toolUse", True)
        self.assertTrue(self.session.final_message.endswith("reading"))
        await self.emit("DONE")
        self.assertEqual(self.session.final_message, "DONE")

    async def test_late_checkpoint_cannot_displace_completed_reply(self):
        await self.emit("42")
        await self.emit("[CHECKPOINT] temporary", "toolUse", True)
        await self.emit("[CHECKPOINT] more work")
        await self.emit("cancelled", "aborted")
        self.assertEqual(self.session.final_message, "42")
        await self.emit("  corrected answer\n")
        self.assertEqual(self.session.final_message, "  corrected answer\n")

    async def test_checkpoint_with_stop_cannot_masquerade_as_final(self):
        await self.emit("[CHECKPOINT] short", "max_tokens")
        await self.emit("[CHECKPOINT] ")
        self.assertEqual(self.session.final_message, "")
        await self.emit("  [CHECKPOINT] verified")
        self.assertEqual(self.session.final_message, "Last checkpoint before interruption:\nverified")
        await self.emit("DONE")
        self.assertEqual(self.session.final_message, "DONE")

    def test_named_tool_cap(self):
        self.assertEqual(harness.referenced_tools("Read `lookup_asset` then `lookup_asset` again"),
                         {"lookup_asset":"direct"})
        self.assertEqual(harness.referenced_tools("skip `*` `a*` `evil/path` `file.pdf`"), {})
        self.assertEqual(len(harness.referenced_tools(" ".join(f"`t{i}`" for i in range(30)))),12)

    def test_tool_guidance_is_conditional(self):
        task = SimpleNamespace(workdir="/app",mcp_servers=[])
        self.assertNotIn("tool_search",harness.task_guidance(task))
        task.mcp_servers = [{"name":"demo"}]
        self.assertIn("tool_search",harness.task_guidance(task))

    def test_one_reply_contract(self):
        for servers in ([], [{"name":"demo"}]):
            text = harness.task_guidance(SimpleNamespace(workdir="/app",mcp_servers=servers))
            self.assertNotIn("When you are done, reply with a short summary", text)
            self.assertEqual(text.count(harness.RESPONSE_GUIDANCE), 1)
            self.assertIn("If verification fails, report the gap", text)
            self.assertIn("When no reply format is specified", text)

    async def test_final_text_is_never_rewritten_to_pass(self):
        for answer in ("Saved the output.", "Done!", "needs review", "APPROVED  17."):
            await self.emit(answer)
            self.assertEqual(self.session.final_message, answer)

    def test_native_and_local_provider_selection(self):
        for key, expected, protocol in [
            ("ANTHROPIC_BASE_URL", "anthropic", "anthropic-messages"),
            ("MODEL_BASE_URL", "model", "openai-completions"),
        ]:
            with patch.dict(os.environ, {key:"http://localhost/v1"}, clear=True):
                name, config = harness.provider()
                self.assertEqual((name, config["api"]), (expected, protocol))


if __name__ == "__main__":
    unittest.main()
