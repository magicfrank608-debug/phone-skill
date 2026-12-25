"""Initialize only the host runtime. Never enumerate devices or start an MCP server."""

import argparse
import json
import os
import shutil
import subprocess as sp
import sys
import tarfile
import tempfile
import zipfile
from http.client import HTTPException
from pathlib import Path

import downloads
from phone_tools import ROOT, node_path, recorder, server, skyphone_path

HERE = Path(__file__).resolve().parent
PY = ROOT / "env" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(*args, cwd=HERE, timeout=300):
    sp.run(args, check=True, timeout=timeout, cwd=cwd)


def valid_node(node):
    if not node:
        return False
    try:
        version = sp.check_output([node, "--version"], timeout=10, text=True)
        return int(version.strip().lstrip("v").split(".")[0]) >= 20
    except (OSError, ValueError, sp.SubprocessError):
        return False


def install_mobile():
    node = node_path()
    if valid_node(node) and server():
        return
    if os.environ.get("PHONE_MCP_SERVER"):
        raise RuntimeError("Check PHONE_MCP_SERVER and PHONE_NODE overrides")
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if not valid_node(node) or not npm or Path(node).is_relative_to(ROOT):
        if os.environ.get("PHONE_NODE") and not valid_node(node):
            raise RuntimeError("Check PHONE_NODE")
        folder = downloads.install("node")
        node = folder / ("node.exe" if os.name == "nt" else "bin/node")
        npm_cli = (
            folder
            / ("node_modules" if os.name == "nt" else "lib/node_modules")
            / "npm/bin/npm-cli.js"
        )
        cmd = [node, npm_cli]
    else:
        cmd = [npm]
    dest = ROOT / "mobile-1.0.22"
    if dest.exists():
        raise RuntimeError(f"Existing incomplete installation at {dest}. Preserved.")
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        stage = Path(tmp) / "mobile"
        stage.mkdir()
        for f in ("package.json", "package-lock.json"):
            shutil.copyfile(HERE / f, stage / f)
        run(
            *cmd,
            "ci",
            "--ignore-scripts",
            "--no-fund",
            "--no-audit",
            "--fetch-retries=1",
            "--cache",
            ROOT / "npm-cache",
            cwd=stage,
        )
        if not (stage / "node_modules/@mobilenext/mobile-mcp/lib/index.js").is_file():
            raise RuntimeError("Missing Mobile MCP entry point")
        stage.rename(dest)
    if not server():
        raise RuntimeError("Mobile MCP unavailable after installation")


def install_skyphone():
    if skyphone_path():
        return
    if os.environ.get("PHONE_SKYPHONE"):
        raise RuntimeError("Check PHONE_SKYPHONE")
    target = ROOT / "skyphone-v0.3.1"
    if target.exists():
        raise RuntimeError(f"Incomplete installation at {target}. Remove it and retry.")
    folder = downloads.install("skyphone")
    if not skyphone_path():
        folder.rename(target)
    if not skyphone_path():
        raise RuntimeError("SkyPhone CLI unavailable after installation")


def install_scrcpy():
    if not recorder():
        if os.environ.get("PHONE_SCRCPY"):
            raise RuntimeError("Check PHONE_SCRCPY")
        downloads.install("scrcpy")
    if not recorder():
        raise RuntimeError("scrcpy not detected")
    sp.check_output([recorder(), "--version"], timeout=15)


def ensure_env():
    if not PY.is_file():
        if (ROOT / "env").exists() and not (ROOT / "env/pyvenv.cfg").is_file():
            raise RuntimeError("Existing non-venv directory at " + str(ROOT / "env"))
        run(sys.executable, "-m", "venv", ROOT / "env")
    probe = "import sys; sys.exit(sys.version_info < (3,10) or sys.prefix == sys.base_prefix)"
    run(PY, "-I", "-c", probe)
    check = """from PIL import Image
import uiautomator2,adbutils
from importlib.metadata import version
def pair(name):
    return tuple(map(int,version(name).split('.')[:2]))
if not (pair('Pillow') >= (10,0) and (3,2)<=pair('uiautomator2')<(4,0) and (2,12)<=pair('adbutils')<(3,0)):
    raise SystemExit(1)
"""
    if sp.run([PY, "-I", "-c", check], check=False, stderr=sp.DEVNULL).returncode:
        run(
            PY,
            "-I",
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--cache-dir",
            ROOT / "pip-cache",
            "-r",
            HERE.parent / "requirements.txt",
        )
        run(PY, "-I", "-c", check)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--base", action="store_true", help="Only install required dependencies"
    )
    args = parser.parse_args()
    ROOT.mkdir(parents=True, exist_ok=True)
    print("Phone runtime:", ROOT, flush=True)
    ensure_env()
    issues = {}
    if not args.base:
        for name, env, install in [
            ("scrcpy", "PHONE_SCRCPY", install_scrcpy),
            ("Mobile MCP", "PHONE_MCP_SERVER", install_mobile),
            ("SkyPhone realtime engine", "PHONE_SKYPHONE", install_skyphone),
        ]:
            if os.environ.get(env) == "off":
                continue
            try:
                print("Checking", name, flush=True)
                install()
            except (
                OSError,
                RuntimeError,
                ValueError,
                HTTPException,
                sp.SubprocessError,
                tarfile.TarError,
                zipfile.BadZipFile,
            ) as exc:
                issues[name] = str(exc)
                print(f"Optional {name}: {exc}", file=sys.stderr)
    status = sp.run(
        [PY, "-B", HERE / "session.py", "--check", "--json"],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf8",
    )
    if not status.stdout:
        raise RuntimeError(status.stderr)
    report = json.loads(status.stdout)
    print(
        json.dumps(
            {"python": str(PY), "checks": report, "issues": issues}, ensure_ascii=True
        )
    )
    if status.returncode:
        print(
            "Base dependencies missing. Check PHONE_ADB or install Android Platform-Tools.",
            file=sys.stderr,
        )
        return 1
    print(
        "Base ready."
        if args.base or issues or not all(report.values())
        else "Full runtime ready."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
