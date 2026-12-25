import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phone" / "scripts"))
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

from observations import Preview, parse_focus
from PIL import Image

from phone import Phone, select


class Test(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.file = Path(self.tmp.name) / "view.png"
        self.p = p = Phone.__new__(Phone)
        p.adb = Mock(return_value=" mCurrentFocus=Window{372 u12 demo.app/.Main}")
        p._capture = Mock(return_value=Image.new("RGB", (1116, 2480), "white"))
        p.mcp = Mock()
        p._tap = Mock()
        p._ui = Mock()
        p._ui.dump_hierarchy.return_value = '<hierarchy><node package="com.android.systemui" text="secret"/></hierarchy>'
        self.s = p.screen("demo.app", user=12)

    def test_users(self):
        self.p.adb.return_value = (
            "UserInfo{0:机主:4c13} running\nUserInfo{12:Work profile:1030} running"
        )
        self.assertEqual(self.p.users(), {0: "机主", 12: "Work profile"})

    def test_profile(self):
        with self.assertRaises(RuntimeError):
            self.p.screen("demo.app", user=0)
        with self.assertRaises(RuntimeError):
            parse_focus("mCurrentFocus=null")

    def test_fallback(self):
        f = self.s.inspect(self.file, width=360)
        self.assertEqual(f.size, (360, 800))
        f.tap(100, 100)
        self.p._tap.assert_called_once_with(311, 311)
        with self.assertRaises(RuntimeError):
            f.tap(0, 0)

    def test_tree(self):
        self.p.ui.dump_hierarchy.return_value = '<hierarchy><node package="demo.app" text="设置"/><node package="demo.app" text="secret" password="true"/></hierarchy>'
        self.assertEqual(len(self.s.inspect(self.file)), 1)
        self.p._capture.assert_not_called()
        self.assertIsInstance(self.s.inspect(self.file, target="missing"), Preview)

    def test_switch(self):
        f = self.s.preview(self.file)
        self.p.adb.return_value = "mCurrentFocus=Window{aa u0 demo.app/.Main}"
        with self.assertRaises(RuntimeError):
            f.tap(1, 1)
        self.p._tap.assert_not_called()

    def test_rotation(self):
        f = self.s.preview(self.file)
        self.p._capture.return_value = Image.new("RGB", (2480, 1116))
        with self.assertRaises(RuntimeError):
            f.tap(1, 1)

    def test_change(self):
        f = self.s.preview(self.file)
        self.p._capture.return_value.paste("black", (0, 0, 40, 40))
        with self.assertRaises(RuntimeError):
            f.tap(2, 2)

    def test_bounds(self):
        f = self.s.preview(self.file)
        for x in (-1, 400, 1.1):
            with self.assertRaises(ValueError):
                f.point(x, 0)
        with self.assertRaises(FileExistsError):
            self.s.preview(self.file)
        f._created -= 61
        with self.assertRaises(RuntimeError):
            f.tap(1, 1)

    def test_wait(self):
        self.assertEqual(
            self.p.wait_for(iter([1, 2]).__next__, lambda v: v == 2, interval=0.01), 2
        )
        with self.assertRaises(TimeoutError):
            self.p.wait_for(lambda: False, timeout=0)
        with self.assertRaises(ValueError):
            self.p.wait_for(Mock(side_effect=ValueError()))

    def test_session(self):
        with (
            patch("phone.Phone", return_value=self.p) as init,
            patch.object(sys, "argv", ["session.py", "--serial", "abc"]),
        ):
            ctx = runpy.run_module("session", run_name="__main__")
            self.assertIs(ctx["p"], self.p)
            init.assert_called_once_with("abc")

    def test_usb(self):
        self.assertEqual(
            select("emulator-5554 device\nusb device\n192.0.2.1:5555 device"), "usb"
        )
        with self.assertRaises(RuntimeError):
            select("a device\nb device")

    def test_adb_tap(self):
        with patch("phone.server", return_value=None):
            Phone._tap(self.p, 20, 40)
            self.p.adb.assert_called_with("shell", "input", "tap", "20", "40")
            self.p.mcp.assert_not_called()

    def test_mcp_tap_no_retry(self):
        with patch("phone.server", return_value=["node", "entry.js"]):
            self.p.adb.reset_mock()
            self.p.mcp.side_effect = RuntimeError
            with self.assertRaises(RuntimeError):
                Phone._tap(self.p, 20, 40)
            self.p.adb.assert_not_called()

    def mcp_process(self, *lines):
        process = Mock()
        process.poll.return_value = None
        process.stdout.readline.side_effect = lines
        return process

    def test_mcp_reconnects_without_replay(self):
        ready = b'{"id": 1, "result": {}}'
        done = b'{"id": 2, "result": {"content": ["ok"]}}'
        dead = self.mcp_process(ready, b"")
        fresh = self.mcp_process(ready, done)
        self.p.serial, self.p.proc = "usb", None
        with (
            patch("phone.server", return_value=["node", "entry.js"]),
            patch("phone.sp.Popen", side_effect=[dead, fresh]) as popen,
            patch("phone.atexit"),
        ):
            with self.assertRaisesRegex(RuntimeError, "stopped or timed out"):
                Phone.mcp(self.p, "type_keys", text="first")
            self.assertIsNone(self.p.proc)
            self.assertEqual(popen.call_count, 1)
            self.assertEqual(Phone.mcp(self.p, "type_keys", text="second"), ["ok"])
        sent = b"".join(c.args[0] for c in fresh.stdin.write.call_args_list)
        self.assertNotIn(b"first", sent)

    def test_mcp_tool_error_keeps_server(self):
        process = self.mcp_process(b'{"id": 2, "error": "bad argument"}')
        self.p.serial, self.p.proc = "usb", process
        with self.assertRaisesRegex(RuntimeError, "bad argument"):
            Phone.mcp(self.p, "type_keys", text="x")
        self.assertIs(self.p.proc, process)

    def test_tools(self):
        import os

        import phone_tools

        with patch.dict(os.environ, {"PHONE_ADB": sys.executable}):
            self.assertTrue(Path(phone_tools.adb_path()).samefile(sys.executable))
        with patch.dict(os.environ, {"PHONE_ADB": str(self.file)}):
            self.assertIsNone(phone_tools.adb_path())

    def test_reject_unverified(self):
        import os

        with (
            patch.dict(os.environ),
            patch("phone.adb_path", return_value=sys.executable),
            patch("phone.sp.check_output", side_effect=["abc device", "unknown"]),
            self.assertRaisesRegex(RuntimeError, "verify USB"),
        ):
            Phone("abc")

    def test_local_check(self):
        with (
            patch("phone.Phone") as init,
            patch.object(sys, "argv", ["session.py", "--check"]),
        ):
            with self.assertRaises(SystemExit):
                runpy.run_module("session", run_name="__main__")
            init.assert_not_called()

    def test_no_optional_tools(self):
        import os

        import phone_tools

        with patch.dict(os.environ, {"PHONE_SCRCPY": "off", "PHONE_MCP_SERVER": "off"}):
            self.assertIsNone(phone_tools.recorder())
            self.assertIsNone(phone_tools.server())
            with (
                self.assertRaises(SystemExit) as outcome,
                patch("phone_tools.adb_path", return_value=sys.executable),
                patch.object(sys, "argv", ["session.py", "--check"]),
            ):
                runpy.run_module("session", run_name="__main__")
            self.assertEqual(outcome.exception.code, 0)

    def test_simple_input(self):
        self.p.type_ascii("test-42")
        self.p.adb.assert_called_with("shell", "input", "text", "test-42")
        for text in ["a;b", "$(id)", "line\n", "a b", "%s", "", "0" * 257]:
            with self.assertRaises(ValueError):
                self.p.type_ascii(text)
        self.assertEqual(self.p.adb.call_count, 2)

    @patch("phone.recorder", return_value=None)
    def test_record_bounds(self, _):
        for n in [0, 0.5, True, 181]:
            with self.assertRaises(ValueError):
                self.p.record(self.file.with_suffix(".mp4"), n)
        with self.assertRaises(ValueError):
            self.p.record(self.file, 4)
        self.p.adb.return_value = ""
        with self.assertRaises(FileNotFoundError):
            self.p.record(self.file.with_suffix(".mp4"), 4)

    @patch("phone.recorder", return_value=None)
    @patch("phone.sp.run")
    def test_android_record(self, run, _):
        self.p.exe, self.p.serial = "adb", "usb"
        dest = self.file.with_suffix(".mp4")
        content = b"\x00\x00\x00\x18ftypmp42"

        def adb(*args):
            if args[0] == "pull":
                Path(args[2]).write_bytes(content)
            return "/system/bin/screenrecord"

        self.p.adb.side_effect = adb
        self.p.record(dest, 4)
        command = run.call_args.args[0]
        self.assertEqual(
            command[:-1],
            ["adb", "-s", "usb", "shell", "screenrecord", "--time-limit", "4"],
        )
        self.p.adb.assert_called_with("shell", "rm", "-f", command[-1])
        self.assertEqual(dest.read_bytes(), content)
        with self.assertRaises(ValueError):
            self.p.record(dest, 3)
        run.assert_called_once()

    @patch("phone.recorder", return_value=None)
    @patch("phone.sp.run", side_effect=TimeoutError)
    def test_cleanup_on_timeout(self, run, _):
        self.p.exe, self.p.serial = "adb", "usb"
        dest = self.file.with_suffix(".mp4")
        with self.assertRaises(TimeoutError):
            self.p.record(dest, 1)
        self.p.adb.assert_called_with("shell", "rm", "-f", run.call_args.args[0][-1])
        self.assertFalse(dest.exists())

    @patch("phone.recorder", return_value="scrcpy")
    @patch("phone.sp.run")
    def test_scrcpy_preferred(self, run, _):
        self.p.serial = "usb"
        self.p.record(self.file.with_suffix(".mp4"), 300)
        self.assertEqual(run.call_args.args[0][0], "scrcpy")
        self.assertIn("--no-audio", run.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
