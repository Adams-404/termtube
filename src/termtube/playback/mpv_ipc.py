"""Async JSON IPC client for mpv's --input-ipc-server Unix domain socket."""

from __future__ import annotations

import asyncio
import json
import os
from typing import Any


class MpvIpcError(RuntimeError):
    """Raised when communication with the mpv IPC socket fails."""


class MpvIpcClient:
    """Asynchronous client for mpv's JSON IPC protocol."""

    def __init__(self, socket_path: str) -> None:
        self.socket_path = socket_path
        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._request_id = 0
        self._lock = asyncio.Lock()

    @property
    def connected(self) -> bool:
        return self._writer is not None and not self._writer.is_closing()

    async def connect(self, timeout: float = 5.0) -> None:
        """Wait for the mpv socket to appear and connect."""
        deadline = asyncio.get_running_loop().time() + timeout
        while True:
            if os.path.exists(self.socket_path):
                try:
                    self._reader, self._writer = await asyncio.open_unix_connection(self.socket_path)
                    return
                except OSError:
                    pass
            if asyncio.get_running_loop().time() >= deadline:
                raise MpvIpcError(f"Timed out waiting for mpv IPC socket: {self.socket_path}")
            await asyncio.sleep(0.05)

    async def command(self, *args: Any, timeout: float = 1.5) -> Any:
        """Send an IPC command and wait for its matching request_id response."""
        if not self.connected or self._reader is None or self._writer is None:
            raise MpvIpcError("Not connected to mpv IPC socket.")

        async with self._lock:
            self._request_id += 1
            req_id = self._request_id
            payload = json.dumps({"command": list(args), "request_id": req_id}).encode("utf-8") + b"\n"
            try:
                self._writer.write(payload)
                await self._writer.drain()

                deadline = asyncio.get_running_loop().time() + timeout
                while True:
                    remaining = deadline - asyncio.get_running_loop().time()
                    if remaining <= 0:
                        raise MpvIpcError(f"Timeout waiting for mpv response to {args[0]}")
                    line = await asyncio.wait_for(self._reader.readline(), timeout=remaining)
                    if not line:
                        raise MpvIpcError("mpv closed IPC connection.")
                    try:
                        msg = json.loads(line.decode("utf-8", errors="replace"))
                    except json.JSONDecodeError:
                        continue
                    if msg.get("request_id") == req_id:
                        if msg.get("error") not in (None, "success"):
                            raise MpvIpcError(f"mpv IPC error: {msg.get('error')}")
                        return msg.get("data")
            except OSError as exc:
                raise MpvIpcError(f"IPC transport error: {exc}") from exc

    async def get_property(self, name: str) -> Any:
        return await self.command("get_property", name)

    async def set_property(self, name: str, value: Any) -> Any:
        return await self.command("set_property", name, value)

    async def close(self) -> None:
        if self._writer is not None:
            try:
                self._writer.close()
                await self._writer.wait_closed()
            except OSError:
                pass
            finally:
                self._writer = None
                self._reader = None
