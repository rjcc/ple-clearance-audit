"""Offline startup and first-message checks for the installed, unmodified server.

Run via the audit workflow inside the kit's network-isolated serve image.
This deliberately starts no model task. It is not the official live smoke test.
"""
import asyncio
import json
import os
from pathlib import Path
import sys
import time

from websockets.asyncio.client import connect


async def run():
    root = Path("/opt/harness/src")
    assert (root / "serve.py").is_file()
    assert not (root / "artifacts").exists()
    started = time.monotonic()
    proc = await asyncio.create_subprocess_exec(
        sys.executable, str(root / "serve.py"), cwd=root, env=dict(os.environ, PORT="8765")
    )
    try:
        async with asyncio.timeout(120):
            for trial in range(3):
                while True:
                    if proc.returncode is not None:
                        raise RuntimeError(f"server exited {proc.returncode}")
                    try:
                        async with connect("ws://127.0.0.1:8765", open_timeout=4) as ws:
                            if trial == 0:
                                print(f"First WebSocket handshake after {time.monotonic()-started:.3f} s")
                            await ws.send("{}")
                            reply = json.loads(await asyncio.wait_for(ws.recv(), timeout=5))
                            assert reply == {"type":"error", "message":"expected a task message first"}
                            print("PASS: connection", trial+1, "received the expected no-task response")
                        break
                    except ConnectionRefusedError:
                        if trial:
                            raise
                        await asyncio.sleep(0.05)
    finally:
        if proc.returncode is None:
            proc.terminate()
        await proc.wait()
    print("Offline protocol check only. No task, model request, file relay or grading.")


asyncio.run(run())
