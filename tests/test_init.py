import io
import json
import os
import sys
import tarfile
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phone" / "scripts"))
import downloads
import init
import session


class InitTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_reject_bad_digest(self):
        response = io.BytesIO(b"download")
        response.geturl = lambda: "https://example.invalid/test"
        with (
            patch("urllib.request.urlopen", return_value=response),
            self.assertRaisesRegex(ValueError, "SHA-256"),
        ):
            downloads.download(response.geturl(), "0" * 64, self.root / "asset")

    def test_block_traversal(self):
        archive = self.root / "bad.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.addfile(tarfile.TarInfo("../escape"))
        with self.assertRaises(ValueError):
            downloads.unpack(archive, self.root / "stage")
        self.assertFalse((self.root / "escape").exists())

    def install_skyphone_archive(self):
        def unpack(_archive, stage):
            folder = stage / "release"
            folder.mkdir(parents=True)
            for name in ("skyphone", "skyphone.exe", "LICENSE"):
                (folder / name).write_text(name)

        with (
            patch.object(downloads, "ROOT", self.root),
            patch("downloads.target", return_value="linux-x64"),
            patch("downloads.download"),
            patch("downloads.unpack", side_effect=unpack),
        ):
            return downloads.install("skyphone")

    def test_skyphone_published_complete(self):
        dest = self.install_skyphone_archive()
        self.assertTrue((dest / "LICENSE").is_file())
        self.assertEqual(self.install_skyphone_archive(), dest)

    def test_skyphone_interrupted_install_is_not_published(self):
        with (
            patch.object(Path, "rename", side_effect=OSError("interrupted")),
            self.assertRaises(OSError),
        ):
            self.install_skyphone_archive()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_skyphone_partial_folder_is_reported(self):
        dest = self.install_skyphone_archive()
        for name in ("skyphone", "skyphone.exe"):
            (dest / name).unlink()
        with self.assertRaisesRegex(RuntimeError, "Incomplete installation"):
            self.install_skyphone_archive()

    def test_offline_check(self):
        with (
            patch("session.adb_path", return_value="adb"),
            patch("session.find_spec", return_value=True),
            patch("session.recorder", return_value=None),
            patch("session.server", return_value=None),
            patch("subprocess.run") as proc,
            redirect_stdout(io.StringIO()) as buf,
        ):
            self.assertEqual(session.check(True), 0)
            self.assertFalse(json.loads(buf.getvalue())["scrcpy"])
            proc.assert_not_called()

    def test_missing_adb(self):
        with (
            patch("session.adb_path", return_value=None),
            redirect_stdout(io.StringIO()) as buf,
        ):
            self.assertEqual(session.check(True), 1)
            self.assertFalse(json.loads(buf.getvalue())["adb"])

    def test_keep_existing_runtime(self):
        with (
            patch("init.server", return_value=["node", "entry.js"]),
            patch("init.valid_node", return_value=True),
            patch("init.recorder", return_value="scrcpy"),
            patch("subprocess.check_output"),
            patch("downloads.install") as install,
        ):
            init.install_mobile()
            init.install_scrcpy()
            install.assert_not_called()

    def simulate(self, args):
        result = Mock(
            returncode=0, stdout='{"adb":true,"scrcpy":false,"Mobile MCP":false}'
        )
        with (
            patch.dict(os.environ, {"PHONE_SCRCPY": "", "PHONE_MCP_SERVER": ""}),
            patch.object(sys, "argv", ["init.py", *args]),
            patch.object(init, "ROOT", self.root),
            patch("init.ensure_env"),
            patch("init.install_scrcpy", side_effect=OSError("offline")) as rec,
            patch("init.install_mobile", side_effect=OSError("offline")) as mcp,
            patch("subprocess.run", return_value=result),
            redirect_stdout(io.StringIO()) as out,
            redirect_stderr(io.StringIO()),
        ):
            self.assertEqual(init.main(), 0)
            self.assertIn("Base ready", out.getvalue())
            return rec.call_count, mcp.call_count

    def test_base_skips_extras(self):
        self.assertEqual(self.simulate(["--base"]), (0, 0))

    def test_optional_failures(self):
        self.assertEqual(self.simulate([]), (1, 1))

    def test_lock(self):
        packages = json.loads(
            (init.HERE / "package-lock.json").read_text(encoding="utf8")
        )["packages"]
        self.assertEqual(
            packages["node_modules/@mobilenext/mobile-mcp"]["version"], "1.0.22"
        )
        for key, item in packages.items():
            if key:
                self.assertTrue(
                    item["resolved"].startswith("https://registry.npmjs.org/")
                )
                self.assertTrue(item["integrity"].startswith("sha512-"))


if __name__ == "__main__":
    unittest.main()
