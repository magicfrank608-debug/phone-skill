"""Unified local and realtime control for the Phone skill.

The local Phone API remains the default. SkyPhone direct MCP tools are an
optional realtime engine and do not sign in or start Skydive sessions.
"""

import json
import re
import subprocess as sp
import threading
from contextlib import contextmanager

from phone_tools import FLAGS, skyphone_path


def _command(phone, idle_secs=5):
    executable = skyphone_path()
    if not executable:
        raise FileNotFoundError(
            "SkyPhone is not installed. Run Phone initialization first."
        )
    if not 0 <= idle_secs <= 60:
        raise ValueError("idle_secs must be between 0 and 60")
    args = [executable, "mcp", "--adb", phone.exe]
    if idle_secs:
        help_text = sp.check_output(
            [executable, "mcp", "--help"],
            text=True,
            encoding="utf8",
            errors="replace",
            timeout=10,
            creationflags=FLAGS,
        )
        if re.search(r"(?<!\S)--control-idle-secs(?=\s|=|$)", help_text):
            args += ["--control-idle-secs", str(idle_secs)]
    return args


class Client:
    def __init__(self, phone, process):
        self.phone, self.process, self.sequence = phone, process, 0

    def _rpc(self, method, params, notify=False):
        self.sequence += 1
        message = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notify:
            message["id"] = self.sequence
        timer = threading.Timer(45, self.process.terminate)
        timer.start()
        try:
            self.process.stdin.write((json.dumps(message) + "\n").encode())
            self.process.stdin.flush()
            if notify:
                return None
            for line in self.process.stdout:
                response = json.loads(line)
                if response.get("id") == self.sequence:
                    if "error" in response:
                        raise RuntimeError(
                            "SkyPhone MCP failed. Inspect the device before retrying."
                        )
                    return response["result"]
            raise RuntimeError(
                "SkyPhone MCP exited. Inspect the device before retrying."
            )
        finally:
            timer.cancel()

    def call(self, tool, **arguments):
        if tool not in {
            "list_devices",
            "screenshot",
            "tap",
            "swipe",
            "tap_text",
            "launch_app",
            "nav",
            "stop_session",
        }:
            raise ValueError(
                "Only direct device tools are available in local realtime mode"
            )
        arguments["serial"] = self.phone.serial
        result = self._rpc("tools/call", {"name": tool, "arguments": arguments})
        if result.get("isError"):
            raise RuntimeError(
                "SkyPhone action failed. Inspect the device before retrying."
            )
        return result["content"]


@contextmanager
def direct(phone, idle_secs=5):
    """Use SkyPhone direct MCP tools without Skydive login or screen sharing."""
    with sp.Popen(
        _command(phone, idle_secs),
        stdin=sp.PIPE,
        stdout=sp.PIPE,
        stderr=sp.DEVNULL,
        creationflags=FLAGS,
    ) as process:
        client = Client(phone, process)
        client._rpc(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "phone", "version": "1.2.0"},
            },
        )
        client._rpc("notifications/initialized", {}, notify=True)
        try:
            yield client
        finally:
            try:
                process.stdin.close()
                process.wait(timeout=12)
            except (OSError, sp.TimeoutExpired):
                process.kill()


def start_skydive(phone, instruction, seconds, *, approved=False):
    """Start one bounded Skydive task only after explicit screen-sharing approval."""
    if approved is not True:
        raise PermissionError(
            "Explicit approval is required before streaming the screen to Skydive"
        )
    if getattr(phone, "allow", None) is not None:
        raise PermissionError("Skydive cannot enforce the app allowlist")
    if (
        not isinstance(instruction, str)
        or not instruction.strip()
        or type(seconds) is not int
        or not 1 <= seconds <= 600
    ):
        raise ValueError("instruction and a 1-600 second limit are required")
    executable = skyphone_path()
    if not executable:
        raise FileNotFoundError("SkyPhone is not installed")
    return sp.run(
        [
            executable,
            "run",
            "--adb",
            phone.exe,
            "--device",
            phone.serial,
            "--text=" + instruction,
            "--once",
            "--max-duration",
            str(seconds),
            "--reconnect-policy",
            "never",
        ],
        stdin=sp.DEVNULL,
        timeout=seconds + 45,
        check=True,
        creationflags=FLAGS,
    )
