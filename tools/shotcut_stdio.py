"""Small stdio client for the pinned Shotcut MCP server."""
import json
import os
from pathlib import Path
import subprocess
from contextlib import contextmanager


@contextmanager
def connect(runtime):
    runtime = Path(runtime).resolve(strict=True)
    shot = runtime / "Shotcut"
    env = dict(os.environ, PYTHONUTF8="1", SHOTCUT_PATH=str(shot/"shotcut.exe"),
               SHOTCUT_MELT_PATH=str(shot/"melt.exe"))
    with subprocess.Popen([runtime/"venv/Scripts/python.exe", runtime/"shotcut-mcp/scripts/shotcut_mcp_server.py"],
                          env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          encoding="utf-8") as proc:
        seq = 0

        def rpc(method, params, notify=False):
            nonlocal seq
            seq += 1
            msg = dict(jsonrpc="2.0", method=method, params=params)
            if not notify:
                msg["id"] = seq
            proc.stdin.write(json.dumps(msg) + "\n")
            proc.stdin.flush()
            if notify:
                return
            for line in proc.stdout:
                reply = json.loads(line)
                if reply.get("id") == seq:
                    if "error" in reply:
                        raise ValueError(reply["error"])
                    return reply["result"]
            raise RuntimeError("Shotcut MCP 提前退出")

        def call(name, **args):
            r = rpc("tools/call", dict(name=name, arguments=args))
            if r.get("isError"):
                raise ValueError(f"{name}: {r['content'][0]['text'][:1600]}")
            return r["structuredContent"] if "structuredContent" in r else json.loads(r["content"][0]["text"])

        try:
            rpc("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                   clientInfo=dict(name="genshin-shotcut", version="1")))
            rpc("notifications/initialized", {}, True)
            yield call
        finally:
            proc.stdin.close()
