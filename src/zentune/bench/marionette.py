"""A minimal Marionette client, using only the standard library.

Marionette is the automation protocol built into Gecko browsers, Zen included.
The wire format is simple: every message is ``<byte length>:<JSON>``. A command
is ``[0, id, name, params]`` and its response is ``[1, id, error, result]``.

Only the handful of commands the benchmark harness needs are wrapped here.
"""

from __future__ import annotations

import json
import socket
import time
from typing import Any


class MarionetteError(RuntimeError):
    """The browser answered a command with an error."""


class Marionette:
    def __init__(self, host: str = "127.0.0.1", port: int = 2828) -> None:
        self.host = host
        self.port = port
        self._sock: socket.socket | None = None
        self._buf = b""
        self._next_id = 1
        self.context = "content"

    # ---- connection -------------------------------------------------------

    def connect(self, timeout: float = 60.0) -> None:
        """Connect, retrying until the browser starts listening."""
        deadline = time.monotonic() + timeout
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            try:
                sock = socket.create_connection((self.host, self.port), timeout=5)
            except OSError as exc:
                last_error = exc
                time.sleep(0.25)
                continue
            sock.settimeout(None)
            self._sock = sock
            hello = self._read_message()
            if not isinstance(hello, dict) or hello.get("marionetteProtocol") != 3:
                raise MarionetteError(f"unexpected handshake: {hello!r}")
            return
        raise TimeoutError(f"Marionette did not accept a connection on port {self.port}: {last_error}")

    def close(self) -> None:
        if self._sock is not None:
            try:
                self._sock.close()
            finally:
                self._sock = None

    # ---- framing ----------------------------------------------------------

    def _read_message(self) -> Any:
        assert self._sock is not None
        while b":" not in self._buf:
            self._recv_more()
        length_text, _, rest = self._buf.partition(b":")
        length = int(length_text)
        self._buf = rest
        while len(self._buf) < length:
            self._recv_more()
        body, self._buf = self._buf[:length], self._buf[length:]
        return json.loads(body.decode("utf-8"))

    def _recv_more(self) -> None:
        assert self._sock is not None
        chunk = self._sock.recv(65536)
        if not chunk:
            raise ConnectionError("Marionette connection closed")
        self._buf += chunk

    def send(self, name: str, params: dict | None = None, timeout: float | None = 300.0) -> Any:
        if self._sock is None:
            raise ConnectionError("not connected")
        msg_id = self._next_id
        self._next_id += 1
        data = json.dumps([0, msg_id, name, params or {}]).encode("utf-8")
        self._sock.sendall(str(len(data)).encode("ascii") + b":" + data)
        self._sock.settimeout(timeout)
        try:
            while True:
                msg = self._read_message()
                if isinstance(msg, list) and len(msg) == 4 and msg[0] == 1 and msg[1] == msg_id:
                    break
        finally:
            if self._sock is not None:
                self._sock.settimeout(None)
        _, _, error, result = msg
        if error:
            raise MarionetteError(f"{name}: {error.get('error')}: {error.get('message')}")
        return result

    # ---- commands ---------------------------------------------------------

    def new_session(self) -> dict:
        return self.send("WebDriver:NewSession", {"capabilities": {"alwaysMatch": {"pageLoadStrategy": "normal"}}})

    def set_context(self, context: str) -> None:
        if context != self.context:
            self.send("Marionette:SetContext", {"value": context})
            self.context = context

    def execute(self, script: str, args: list | None = None, *, context: str | None = None,
                timeout_ms: int = 120_000) -> Any:
        """Run a synchronous script. ``return`` gives the result back."""
        if context:
            self.set_context(context)
        result = self.send("WebDriver:ExecuteScript",
                           {"script": script, "args": args or [], "scriptTimeout": timeout_ms},
                           timeout=timeout_ms / 1000 + 30)
        return result.get("value") if isinstance(result, dict) else result

    def execute_async(self, script: str, args: list | None = None, *, context: str | None = None,
                      timeout_ms: int = 120_000) -> Any:
        """Run a script that calls ``arguments[arguments.length - 1](value)`` when done."""
        if context:
            self.set_context(context)
        self.send("WebDriver:SetTimeouts", {"script": timeout_ms})
        result = self.send("WebDriver:ExecuteAsyncScript",
                           {"script": script, "args": args or []},
                           timeout=timeout_ms / 1000 + 30)
        return result.get("value") if isinstance(result, dict) else result

    def navigate(self, url: str) -> None:
        self.set_context("content")
        self.send("WebDriver:Navigate", {"url": url})

    def window_handles(self) -> list[str]:
        return self.send("WebDriver:GetWindowHandles")

    def switch_to_window(self, handle: str) -> None:
        self.send("WebDriver:SwitchToWindow", {"handle": handle, "focus": True})

    def switch_to_frame(self, index: int | None) -> None:
        """Switch into the index-th child frame of the current one, or back to the top with None."""
        self.send("WebDriver:SwitchToFrame", {} if index is None else {"id": index})

    def switch_to_parent_frame(self) -> None:
        self.send("WebDriver:SwitchToParentFrame")

    def install_addon(self, path: str) -> str:
        """Install a signed extension permanently into the running profile; returns its ID."""
        result = self.send("Addon:Install", {"path": path, "temporary": False}, timeout=120)
        return result.get("value") if isinstance(result, dict) else result

    def set_window_rect(self, width: int, height: int, x: int = 40, y: int = 40) -> None:
        self.set_context("chrome")
        self.send("WebDriver:SetWindowRect", {"x": x, "y": y, "width": width, "height": height})

    def perform_actions(self, actions: list[dict]) -> None:
        self.send("WebDriver:PerformActions", {"actions": actions})
        self.send("WebDriver:ReleaseActions")

    def quit(self) -> None:
        try:
            self.send("Marionette:Quit", {"flags": ["eForceQuit"]}, timeout=60)
        except (ConnectionError, OSError, MarionetteError):
            pass
        finally:
            self.close()
