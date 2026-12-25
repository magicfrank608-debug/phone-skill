import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phone" / "scripts"))
import realtime


class FakePhone:
    exe = "adb"
    serial = "serial-1"


class RealtimeTests(unittest.TestCase):
    def test_command_uses_idle_reuse_when_supported(self):
        with (
            patch("realtime.skyphone_path", return_value="skyphone"),
            patch(
                "realtime.sp.check_output",
                return_value="usage --control-idle-secs SECONDS",
            ),
        ):
            self.assertEqual(
                realtime._command(FakePhone(), 7),
                ["skyphone", "mcp", "--adb", "adb", "--control-idle-secs", "7"],
            )

    def test_command_falls_back_for_current_release(self):
        with (
            patch("realtime.skyphone_path", return_value="skyphone"),
            patch("realtime.sp.check_output", return_value="usage --adb PATH"),
        ):
            self.assertEqual(
                realtime._command(FakePhone(), 7), ["skyphone", "mcp", "--adb", "adb"]
            )

    def test_direct_call_adds_serial(self):
        process = Mock()
        process.stdin = Mock()
        process.stdout = iter(['{"id": 1, "result": {"content": []}}'])
        client = realtime.Client(FakePhone(), process)
        self.assertEqual(client.call("screenshot"), [])
        payload = process.stdin.write.call_args.args[0].decode()
        self.assertIn('"serial": "serial-1"', payload)

    def test_ai_control_requires_explicit_approval(self):
        with self.assertRaises(PermissionError):
            realtime.start_skydive(FakePhone(), "open settings", 10)

    def test_ai_control_refuses_allowlist(self):
        phone = FakePhone()
        phone.allow = frozenset({"demo.app"})
        with (
            patch("realtime.sp.run") as run,
            self.assertRaisesRegex(PermissionError, "allowlist"),
        ):
            realtime.start_skydive(phone, "open settings", 10, approved=True)
        run.assert_not_called()

    def test_ai_control_is_bounded(self):
        with self.assertRaises(ValueError):
            realtime.start_skydive(FakePhone(), "open settings", 601, approved=True)


if __name__ == "__main__":
    unittest.main()
