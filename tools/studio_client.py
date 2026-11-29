"""Client for Roblox Studio's built-in MCP server (StudioMCP.exe), used by the library's tools to
run Luau in Studio, insert assets and read things back. Windows only (finds Studio through
%LOCALAPPDATA%), Python 3.13.

    from studio_client import StudioMCP
    mcp = StudioMCP()
    print(mcp.luau("return game.PlaceId"))
    mcp.close()

If more than one Studio window is open, it talks to the one with a place open.
"""

from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import winreg
from pathlib import Path

PROTOCOL_VERSION = "2025-06-18"


def find_studio_mcp() -> str:
    versions = Path(os.environ["LOCALAPPDATA"]) / "Roblox" / "Versions"
    candidates = sorted(versions.glob("*/StudioMCP.exe"), key=lambda p: p.stat().st_mtime, reverse=True)
    if candidates:
        return str(candidates[0])
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Roblox\RobloxStudio") as key:
        content, _ = winreg.QueryValueEx(key, "ContentFolder")
    return str(Path(content).parent / "StudioMCP.exe")


class StudioMCP:
    def __init__(self, timeout: float = 180.0) -> None:
        self.timeout = timeout
        self.proc = subprocess.Popen(
            [find_studio_mcp()],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            bufsize=1,
        )
        self._next_id = 0
        self._lines: queue.Queue[str | None] = queue.Queue()
        threading.Thread(target=self._pump, daemon=True).start()
        threading.Thread(target=self._drain_stderr, daemon=True).start()
        self.request(
            "initialize",
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "bot-rpg-tools", "version": "0.2"},
            },
        )
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self._studio_id: str | None = None

    def _pump(self) -> None:
        assert self.proc.stdout
        for line in self.proc.stdout:
            self._lines.put(line)
        self._lines.put(None)

    def _drain_stderr(self) -> None:
        assert self.proc.stderr
        for _ in self.proc.stderr:
            pass

    def _send(self, msg: dict) -> None:
        assert self.proc.stdin
        self.proc.stdin.write(json.dumps(msg) + "\n")
        self.proc.stdin.flush()

    def request(self, method: str, params: dict | None = None) -> dict:
        self._next_id += 1
        rid = self._next_id
        msg: dict = {"jsonrpc": "2.0", "id": rid, "method": method}
        if params is not None:
            msg["params"] = params
        self._send(msg)
        while True:
            try:
                line = self._lines.get(timeout=self.timeout)
            except queue.Empty:
                raise TimeoutError(f"No response to {method} within {self.timeout}s")
            if line is None:
                raise RuntimeError("StudioMCP exited")
            line = line.strip()
            if not line:
                continue
            try:
                data = json.loads(line)
            except json.JSONDecodeError:
                continue
            if data.get("id") == rid:
                if "error" in data:
                    raise RuntimeError(json.dumps(data["error"]))
                return data["result"]

    def tools(self) -> list[dict]:
        return self.request("tools/list", {})["tools"]

    @property
    def studio_id(self) -> str:
        if self._studio_id is None:
            studios = json.loads(self.call_raw("list_roblox_studios", {}))["studios"]
            if not studios:
                raise RuntimeError("No Roblox Studio instance is connected")
            wanted = os.environ.get("STUDIO_NAME")
            # prefer the window that has a place open (the start page shows up as "Unavailable")
            open_places = [s for s in studios if s.get("mode") != "Unavailable"] or studios
            pick = next((s for s in studios if wanted and s["name"] == wanted), open_places[0])
            self._studio_id = pick["id"]
        return self._studio_id

    def call_result(self, name: str, arguments: dict) -> dict:
        if name != "list_roblox_studios" and "studio_id" not in arguments:
            arguments = {**arguments, "studio_id": self.studio_id}
        return self.request("tools/call", {"name": name, "arguments": arguments})

    def call_raw(self, name: str, arguments: dict) -> str:
        result = self.call_result(name, arguments)
        text = "\n".join(c.get("text", "") for c in result.get("content", []) if c.get("type") == "text")
        if result.get("isError"):
            raise RuntimeError(text)
        return text

    def luau(self, code: str, datamodel: str = "Edit") -> str:
        return self.call_raw("execute_luau", {"code": code, "datamodel_type": datamodel})

    def close(self) -> None:
        try:
            self.proc.terminate()
        except OSError:
            pass
