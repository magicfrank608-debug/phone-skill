"""USB Android session with optional local Mobile MCP and scrcpy."""

import atexit
import json
import os
import re
import secrets
import shutil
import subprocess as sp
import tempfile
from pathlib import Path

from observations import Observations
from phone_tools import FLAGS, adb_path, recorder, server


def select(output, serial=None):
    choices = []
    for line in output.splitlines():
        fields = line.split()
        if len(fields) < 2 or fields[1] != "device":
            continue
        key = fields[0]
        if key.startswith("emulator-") or ":" in key or "_adb-tls-" in key:
            continue
        if serial is None or key == serial:
            choices.append(key)
    if len(choices) != 1:
        raise RuntimeError("Need one verified hardware device")
    return choices[0]


class Phone(Observations):
    def __init__(self, serial=None):
        executable = adb_path()
        if not executable:
            raise FileNotFoundError("Install Android platform-tools or set PHONE_ADB")
        adb = Path(executable).resolve()
        self.exe = str(adb)
        os.environ.update(
            ADB=self.exe,
            ADBUTILS_ADB_PATH=self.exe,
            MOBILEMCP_LEGACY_ROBOT="1",
            MOBILEMCP_DISABLE_TELEMETRY="1",
            DO_NOT_TRACK="1",
            PATH=str(adb.parent) + os.pathsep + os.environ["PATH"],
        )
        out = sp.check_output([self.exe, "devices", "-l"], timeout=10, text=True)
        self.serial = select(out, serial)
        try:
            usb = sp.check_output(
                [self.exe, "-d", "get-serialno"],
                timeout=10,
                text=True,
                stderr=sp.DEVNULL,
            ).strip()
        except sp.CalledProcessError:
            usb = None
        if usb != self.serial and not any(
            fields[:2] == [self.serial, "device"]
            and any(v.startswith("usb:") for v in fields[2:])
            for fields in map(str.split, out.splitlines())
        ):
            raise RuntimeError("Cannot verify USB device")
        if self.adb("shell", "getprop", "ro.kernel.qemu").strip() == "1":
            raise RuntimeError("Unexpected device transport or emulator")
        os.environ["ANDROID_SERIAL"] = self.serial
        self._ui = self.proc = None

    def adb(self, *args):
        return sp.check_output(
            [self.exe, "-s", self.serial, *args],
            timeout=60,
            encoding="utf8",
            errors="replace",
        )

    @property
    def ui(self):
        if self._ui is None:
            import uiautomator2

            self._ui = uiautomator2.connect(self.serial)
        return self._ui

    def _close_mcp(self):
        proc, self.proc = self.proc, None
        if proc is None:
            return
        atexit.unregister(proc.terminate)
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except sp.TimeoutExpired:
            proc.kill()
            proc.wait()
        for pipe in (proc.stdin, proc.stdout):
            try:
                pipe.close()
            except OSError:
                pass

    def mcp(self, name, **args):
        if self.proc is not None and self.proc.poll() is not None:
            self._close_mcp()
        if self.proc is None:
            command = server()
            if not command:
                raise FileNotFoundError(
                    "Mobile MCP needs Node.js and a local server. See PHONE_MCP_SERVER."
                )
            self.proc = sp.Popen(
                command,
                stdin=sp.PIPE,
                stdout=sp.PIPE,
                stderr=sp.DEVNULL,
                creationflags=FLAGS,
            )
            atexit.register(self.proc.terminate)
            self._rpc(
                "initialize",
                {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "phone", "version": "1"},
                },
                1,
            )
            self._rpc("notifications/initialized", {}, None)
        args["device"] = self.serial
        r = self._rpc("tools/call", {"name": "mobile_" + name, "arguments": args}, 2)
        if r.get("isError"):
            raise RuntimeError(str(r)[:300])
        return r["content"]

    def _rpc(self, method, params, rid):
        import threading

        q = {"jsonrpc": "2.0", "method": method, "params": params}
        if rid:
            q["id"] = rid
        timer = threading.Timer(45, self.proc.terminate)
        timer.start()
        in_sync = False
        try:
            self.proc.stdin.write((json.dumps(q) + "\n").encode())
            self.proc.stdin.flush()
            while rid:
                line = self.proc.stdout.readline()
                if not line:
                    raise RuntimeError("Mobile MCP stopped or timed out")
                reply = json.loads(line)
                if reply.get("id") == rid:
                    # A failed handshake leaves an unusable server. Tool errors do not.
                    in_sync = method != "initialize" or "error" not in reply
                    if "error" in reply:
                        raise RuntimeError(reply["error"])
                    return reply["result"]
            in_sync = True
        finally:
            timer.cancel()
            if not in_sync:
                # Next call starts a fresh server. Never replay this one.
                self._close_mcp()

    def realtime(self, idle_secs=5):
        """Return the unified SkyPhone direct-MCP context for this verified device."""
        from realtime import direct

        return direct(self, idle_secs)

    def _tap(self, x, y):
        if server():
            return self.mcp("click_on_screen_at_coordinates", x=x, y=y)
        return self.adb("shell", "input", "tap", str(x), str(y))

    def type_ascii(self, text):
        """Enter simple text in an already verified input. Never submit."""
        if not isinstance(text, str) or not re.fullmatch(
            r"[a-zA-Z0-9._@/+:-]{1,256}", text
        ):
            raise ValueError("Use 1-256 ASCII letters, digits or ._@/+:-")
        return self.adb("shell", "input", "text", text)

    def shot(self, path):
        image = self._capture()
        image.save(path)
        return image.size

    def record(self, path, seconds):
        if type(seconds) is not int or not 0 < seconds <= 600 or Path(path).exists():
            raise ValueError("Check duration and path")
        exe = recorder()
        if not exe:
            return self._record_android(Path(path), seconds)
        sp.run(
            [
                exe,
                "-s",
                self.serial,
                "--no-window",
                "--no-control",
                "--no-audio",
                "--record=" + str(path),
                "--time-limit=" + str(seconds),
            ],
            check=True,
            timeout=seconds + 20,
            creationflags=FLAGS,
        )

    def _record_android(self, path, seconds):
        """Bounded, silent recording on Android devices with screenrecord."""
        if seconds > 180 or path.suffix.lower() != ".mp4":
            raise ValueError(
                "Android recording needs .mp4 and 1-180 seconds. Install scrcpy for longer clips."
            )
        if not path.parent.is_dir():
            raise FileNotFoundError(path.parent)
        if not self.adb("shell", "command -v screenrecord || true").strip():
            raise FileNotFoundError(
                "No Android screenrecord. Install scrcpy or set PHONE_SCRCPY."
            )
        remote = "/data/local/tmp/phone-" + secrets.token_hex(16) + ".mp4"
        with tempfile.TemporaryDirectory(dir=path.parent) as folder:
            clip = Path(folder) / "capture.mp4"
            try:
                sp.run(
                    [
                        self.exe,
                        "-s",
                        self.serial,
                        "shell",
                        "screenrecord",
                        "--time-limit",
                        str(seconds),
                        remote,
                    ],
                    check=True,
                    timeout=seconds + 20,
                    creationflags=FLAGS,
                )
                self.adb("pull", remote, str(clip.resolve()))
            finally:
                self.adb("shell", "rm", "-f", remote)
            with clip.open("rb") as source:
                if source.read(12)[4:8] != b"ftyp":
                    raise RuntimeError("Android returned no usable MP4 header")
                source.seek(0)
                with path.open("xb") as dest:
                    shutil.copyfileobj(source, dest)
