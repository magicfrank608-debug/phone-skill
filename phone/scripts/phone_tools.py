"""Local dependency discovery. Checking paths never connects to a device."""

import os
import shutil
import subprocess
from pathlib import Path

HOME = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex").expanduser()
ROOT = Path(os.environ.get("PHONE_RUNTIME") or HOME / "phone-mcp-runtime").expanduser()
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
    return binary("adb", candidates)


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


def server():
    if os.environ.get("PHONE_MCP_SERVER") == "off":
        return None
    entry = Path(
        os.environ.get("PHONE_MCP_SERVER")
        or ROOT / "node_modules/@mobilenext/mobile-mcp/lib/index.js"
    ).expanduser()
    node = binary("node")
    if node and entry.is_file():
        return [node, str(entry)]
    return None
