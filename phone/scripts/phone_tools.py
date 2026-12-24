"""Local dependency discovery. Checking paths never connects to a device."""

import os
import shutil
import subprocess
from pathlib import Path

HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
ROOT = (
    Path(os.environ.get("PHONE_RUNTIME") or HOME / "phone-mcp-runtime")
    .expanduser()
    .resolve()
)
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def binary(name, candidates=()):
    override = os.environ.get("PHONE_" + name.upper())
    if override:
        return shutil.which(os.path.expanduser(override))
    for candidate in candidates:
        found = shutil.which(str(candidate)) or (
            shutil.which(str(candidate) + ".exe") if os.name == "nt" else None
        )
        if found:
            return found
    return shutil.which(name)


def adb_path():
    candidates = []
    local = ROOT / "adb.path"
    if local.is_file():
        candidates.append(
            Path(local.read_text(encoding="utf-8-sig").strip()).expanduser()
        )
    for var in ("ADB", "ADBUTILS_ADB_PATH"):
        if os.environ.get(var):
            candidates.append(Path(os.environ[var]))
    for var in ("ANDROID_HOME", "ANDROID_SDK_ROOT"):
        if os.environ.get(var):
            candidates.append(Path(os.environ[var]) / "platform-tools" / "adb")
    adb = binary("adb", candidates)
    if adb or os.environ.get("PHONE_ADB"):
        return adb
    from importlib.util import find_spec

    spec = find_spec("adbutils")
    if spec and spec.origin:
        exe = (
            Path(spec.origin).parent
            / "binaries"
            / ("adb.exe" if os.name == "nt" else "adb")
        )
        return shutil.which(str(exe))
    return None


def recorder():
    if os.environ.get("PHONE_SCRCPY") == "off":
        return None
    return binary(
        "scrcpy",
        [
            ROOT / "bin" / "scrcpy",
            *(
                folder / "scrcpy"
                for folder in sorted(ROOT.glob("scrcpy*"), reverse=True)
                if folder.is_dir()
            ),
        ],
    )


def node_path():
    local = [
        x / ("node.exe" if os.name == "nt" else "bin/node")
        for x in ROOT.glob("node-v24.19.0-*")
    ]
    return binary("node", local)


def server():
    if os.environ.get("PHONE_MCP_SERVER") == "off":
        return None
    entry = Path(
        os.environ.get("PHONE_MCP_SERVER")
        or ROOT / "node_modules/@mobilenext/mobile-mcp/lib/index.js"
    ).expanduser()
    if not entry.is_file() and not os.environ.get("PHONE_MCP_SERVER"):
        entry = (
            ROOT / "mobile-1.0.22" / "node_modules/@mobilenext/mobile-mcp/lib/index.js"
        )
    node = node_path()
    if node and entry.is_file():
        return [node, str(entry)]
    return None


def skyphone_path():
    """Return the unified realtime engine when it is installed and executable."""
    if os.environ.get("PHONE_SKYPHONE") == "off":
        return None
    override = os.environ.get("PHONE_SKYPHONE")
    if override:
        return binary("skyphone", [Path(override)])
    name = "skyphone.exe" if os.name == "nt" else "skyphone"
    candidates = []
    if os.name == "nt" and os.environ.get("LOCALAPPDATA"):
        candidates.append(
            Path(os.environ["LOCALAPPDATA"]) / "Programs" / "SkyPhone" / name
        )
    candidates.extend(
        [
            ROOT / "skyphone-v0.3.1" / name,
            Path.home() / ".local" / "bin" / name,
            Path.home() / ".cargo" / "bin" / name,
        ]
    )
    return binary("skyphone", candidates)
