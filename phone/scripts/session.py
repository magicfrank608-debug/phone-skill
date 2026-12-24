"""One interactive process per explicitly authorized task."""

import argparse
from importlib.util import find_spec

from phone_tools import adb_path, recorder, server


def check():
    deps = {
        "adb": bool(adb_path()),
        "Pillow": bool(find_spec("PIL")),
        "uiautomator2": bool(find_spec("uiautomator2")),
    }
    optional = {"Mobile MCP": bool(server()), "scrcpy": bool(recorder())}
    for name, ok in {**deps, **optional}.items():
        print(
            name, "found" if ok else "missing", "(optional)" if name in optional else ""
        )
    if not optional["Mobile MCP"]:
        print(
            "Using ADB for taps. For p.mcp(), install Node.js 20+ and @mobilenext/mobile-mcp in PHONE_RUNTIME."
        )
    if not optional["scrcpy"]:
        print(
            "Recording will try Android screenrecord (MP4, 1-180 s). For longer recordings install scrcpy or set PHONE_SCRCPY."
        )
    if not deps["adb"]:
        print(
            "Install Android SDK Platform-Tools and add adb to PATH or set PHONE_ADB."
        )
    if not deps["Pillow"] or not deps["uiautomator2"]:
        print(
            "From the phone skill directory: python -m pip install -r requirements.txt"
        )
    return 0 if all(deps.values()) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--serial")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Discover dependencies without contacting a phone",
    )
    args = parser.parse_args()
    if args.check:
        raise SystemExit(check())
    from phone import Phone

    p = Phone(args.serial)
    print("USB ready. Use p.focus(), p.users() or p.screen(package, user=uid).")
