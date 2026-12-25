"""One interactive process per explicitly authorized task."""

import argparse
import json
from importlib.util import find_spec

from phone_tools import adb_path, recorder, server, skyphone_path


def check(as_json=False):
    deps = {
        "adb": bool(adb_path()),
        "Pillow": bool(find_spec("PIL")),
        "uiautomator2": bool(find_spec("uiautomator2")),
    }
    optional = {
        "Mobile MCP": bool(server()),
        "scrcpy": bool(recorder()),
        "SkyPhone realtime": bool(skyphone_path()),
    }
    if as_json:
        print(json.dumps({**deps, **optional}))
        return 0 if all(deps.values()) else 1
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
    if not optional["SkyPhone realtime"]:
        print(
            "Realtime mode is unavailable. Run Phone initialization or set PHONE_SKYPHONE."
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
        "--allow",
        action="append",
        metavar="PACKAGE",
        help="Only send input to this app. Repeat for more apps",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Discover dependencies without contacting a phone",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Report dependencies as JSON without connecting",
    )
    args = parser.parse_args()
    if args.check or args.json:
        raise SystemExit(check(args.json))
    from phone import Phone

    p = Phone(args.serial, allow=args.allow)
    print("USB ready. Use p.focus(), p.users() or p.screen(package, user=uid).")
