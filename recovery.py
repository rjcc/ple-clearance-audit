"""Paired deterministic interruption test, no models or benchmark tasks."""
import asyncio
import json
import sys
from pathlib import Path

from websockets.asyncio.client import connect
from websockets.asyncio.server import serve

# Run in a separate Python process for each checkout.
sys.path.insert(0, str(Path(sys.argv[1]).resolve()))
import harness
import taskbridge


def event(text, reason="stop", tool=False):
    content = [{"type":"text", "text":text}]
    if tool:
        content.append({"type":"toolCall", "name":"read", "id":"sample", "arguments":{}})
    return {"type":"message_end", "message":{
        "role":"assistant", "stopReason":reason, "content":content}}


saved = "Verified output in report.csv. Review of the annex remains open."
checkpoint = event("[CHECKPOINT] "+saved, "toolUse", True)
progress = event("I will now inspect the annex.", "toolUse", True)
blank = event("", "toolUse", True)
final = "Revised report and annex verified."
interruptions = {
    "next_tool": [checkpoint, progress],
    "error": [checkpoint, event("Request failed", "error")],
    "truncated": [checkpoint, event("Checking the", "length")],
    "aborted": [checkpoint, event("Reopening", "aborted")],
    "silent_tool": [checkpoint, blank],
}
controls = {
    "normal_final": ([event(final)], final),
    "superseding_answer": ([checkpoint, progress, event(final)], final),
    "strict_format": ([progress, event("42")], "42"),
}
# Both versions see identical events. A simulator supplies the model turns.
# The connection, cancellation reader, event parser and final frame are real.
async def trial(events, cancel):
    async def handler(session):
        run = harness.Run(session, "fixture")
        for step in events:
            await run.on_line(json.dumps(step).encode())
        if cancel:
            await session.log("events delivered")
            await session.cancelled.wait()
            raise taskbridge.Cancelled()
        return session.final_message

    async def server(ws):
        await taskbridge._session(ws, handler)

    async with serve(server,"127.0.0.1",0) as sock:
        port = sock.sockets[0].getsockname()[1]
        async with connect(f"ws://127.0.0.1:{port}") as client:
            await client.send(json.dumps({"type":"task","instruction":"synthetic example"}))
            async for msg in client:
                frame = json.loads(msg)
                if frame["type"]=="log" and "events delivered" in msg:
                    await client.send(json.dumps({"type":"cancel"}))
                if frame["type"]=="done":
                    return frame["final_message"]
    raise AssertionError("no final frame")


async def main():
    hits = clean = 0
    for name, events in interruptions.items():
        text = await asyncio.wait_for(trial(events, True), 10)
        hits += saved in text
        print(name, "retained:", saved in text, "returned:", repr(text))
    for name,(events,expected) in controls.items():
        text = await asyncio.wait_for(trial(events, False), 10)
        clean += text == expected
        print(name, "correct:", text == expected)
    print("CHECKPOINTS", hits, "/", len(interruptions), "CLEAN",clean,"/",len(controls))
    assert clean == len(controls)
    if sys.argv[2]=="handoff":
        assert hits == len(interruptions)

asyncio.run(main())
