"""Read-only observations and guarded actions for the phone skill."""

import re
import subprocess
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageChops, ImageStat


def wait_for(probe, accept=bool, *, timeout=8, interval=0.35):
    """Return the matching observation. Never retry exceptions or UI actions."""
    if timeout < 0 or interval <= 0:
        raise ValueError("Invalid polling interval or timeout")
    deadline = time.monotonic() + timeout
    while True:
        value = probe()
        if accept(value):
            return value
        left = deadline - time.monotonic()
        if left <= 0:
            raise TimeoutError("Condition not observed")
        time.sleep(min(left, interval))


@dataclass(frozen=True)
class Focus:
    user: int
    package: str
    activity: str


def parse_focus(output):
    match = re.search(
        r"mCurrentFocus=Window\{[^}\n]*?\bu(\d+)\s+([\w.]+)/([^\s}]+)", output
    )
    if not match:
        raise RuntimeError("Unclear foreground window; check screen before continuing")
    return Focus(int(match[1]), match[2], match[3])


def controls(xml, package):
    result = []
    for node in ET.fromstring(xml).iter("node"):
        a = node.attrib
        if a.get("package") != package or a.get("visible-to-user") == "false":
            continue
        if a.get("password") == "true":
            continue
        item = {k: a[k] for k in ("text", "content-desc", "resource-id") if a.get(k)}
        if item:
            result.append(dict(item, bounds=a.get("bounds")))
    return result


class Observations:
    wait_for = staticmethod(wait_for)

    def focus(self):
        return parse_focus(
            self.adb(
                "shell",
                "dumpsys window windows | grep -m 1 mCurrentFocus || dumpsys window | grep -m 1 mCurrentFocus",
            )
        )

    def users(self):
        output = self.adb("shell", "pm", "list", "users")
        return {
            int(i): name
            for i, name in re.findall(r"UserInfo\{(\d+):(.+?):[0-9a-fA-F]+\}", output)
        }

    def screen(self, package, *, user):
        return Screen(self, package, user)

    def _capture(self):
        raw = subprocess.check_output(
            [self.exe, "-s", self.serial, "exec-out", "screencap", "-p"], timeout=12
        )
        with Image.open(BytesIO(raw)) as im:
            return im.convert("RGB")


class Screen:
    def __init__(self, phone, package, user):
        self.phone = phone
        self.focus = phone.focus()
        if (self.focus.user, self.focus.package) != (user, package):
            raise RuntimeError("Unexpected profile or package")

    def check(self):
        if self.phone.focus() != self.focus:
            raise RuntimeError("Foreground changed; inspect again")

    def inspect(self, path, *, target=None, width=400):
        """Return matching controls, or a preview for manual inspection."""
        self.check()
        items = controls(self.phone.ui.dump_hierarchy(), self.focus.package)
        self.check()
        if target is not None:
            items = [
                i
                for i in items
                if any(
                    i.get(k) == target for k in ("text", "content-desc", "resource-id")
                )
            ]
        return items or self.preview(path, width=width)

    def preview(self, path, *, width=400):
        self.check()
        image = self.phone._capture()
        self.check()
        return Preview(self, image, path, width)


class Preview:
    def __init__(self, screen, image, path, width):
        if not isinstance(width, int) or width < 1:
            raise ValueError("Invalid preview width")
        self.screen = screen
        self.path = Path(path)
        self.original = image.size
        width = min(width, image.width)
        self.size = width, max(1, round(width * image.height / image.width))
        self._image = image.resize(self.size, Image.Resampling.LANCZOS)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("xb") as f:
            self._image.save(f, format="PNG")
        self._created = time.monotonic()
        self._used = False

    def __repr__(self):
        return f"Preview({self.path}, {self.size} -> {self.original})"

    def point(self, x, y):
        if not all(
            isinstance(n, int) and 0 <= n < limit for n, limit in zip((x, y), self.size)
        ):
            raise ValueError("Outside preview")
        return tuple(
            int((n + 0.5) * full / small)
            for n, small, full in zip((x, y), self.size, self.original)
        )

    def tap(self, x, y):
        pos = self.point(x, y)
        if self._used or time.monotonic() - self._created > 60:
            raise RuntimeError("Preview expired; inspect again")
        self._used = True
        self.screen.check()
        phone = self.screen.phone
        current = phone._capture()
        if current.size != self.original:
            raise RuntimeError("Display dimensions changed")
        diff = ImageChops.difference(
            self._image, current.resize(self.size, Image.Resampling.LANCZOS)
        )
        box = (
            max(0, x - 16),
            max(0, y - 16),
            min(x + 17, diff.width),
            min(y + 17, diff.height),
        )
        if (
            max(ImageStat.Stat(diff).mean) > 4
            or max(ImageStat.Stat(diff.crop(box)).mean) > 2
        ):
            raise RuntimeError("Screen changed; inspect again")
        self.screen.check()
        return phone._tap(*pos)
