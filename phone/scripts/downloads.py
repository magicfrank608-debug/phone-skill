"""Pinned standalone tools for Phone. Never extract outside a fresh staging dir."""

import hashlib
import os
import platform
import shutil
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from phone_tools import ROOT

NODE = {
    "win-x64": "57f71ab3652e797d84acddc79c81cc9ff1c6ddb2a1974cdb83f00fee9bff4c73",
    "win-arm64": "8502f4a50b458d4cc38ed8f2001556c2cd239d464920f74017926ccb1e1c157f",
    "darwin-x64": "d1b5e999db158c62fe8f7267a4476b035d8bd93b1a605bac24a3f0dd166e3316",
    "darwin-arm64": "8294b7aa9b03997481c06babf1e8b270c859358f27da57a11509afe537ac381d",
    "linux-x64": "f625d97cd707df4ff96254916fbc5ff014f09c09effe5a1e0ca8f6d41a8789d4",
    "linux-arm64": "d28c8a5bf0a808f0ed434a1dce8c54ae98f0371c0bd86ac58abc613f73e6643f",
}
SCRCPY = {
    "win-x64": (
        "win64",
        "c605b06a5875f54dcceecc499dcee0eca0e3102ecfacf738660c12dbcbdc78d4",
    ),
    "win-arm64": (
        "winarm64",
        "d8ef91552640f896fd79a8d09e0ed7b8dac7fc43263e26e4203b680c7a287ddc",
    ),
    "darwin-arm64": (
        "macos-aarch64",
        "7b7a3323ab4936bcfee60b4312c58406a8367339f528f5d3a0b871798a8eaa26",
    ),
    "darwin-x64": (
        "macos-x86_64",
        "54a6b3184c72d6fb1a0dda7cb1f38cc6c83ea76f1d8d5ff221fe1a6870a2af93",
    ),
    "linux-x64": (
        "linux-x86_64",
        "2baf9aa7ce484f23fea9acde48dc9d339a271c04ba36df301a6741ffa96e769e",
    ),
}


def target():
    arch = platform.machine().lower()
    arch = {"amd64": "x64", "x86_64": "x64", "aarch64": "arm64"}.get(arch, arch)
    return ("win" if os.name == "nt" else sys.platform) + "-" + arch


def download(url, expected, dest):
    digest = hashlib.sha256()
    with urllib.request.urlopen(url, timeout=60) as response, dest.open("xb") as out:
        if not response.geturl().startswith("https://"):
            raise ValueError("HTTPS required")
        while chunk := response.read(1024 * 1024):
            digest.update(chunk)
            out.write(chunk)
    if digest.hexdigest() != expected:
        raise ValueError("SHA-256 mismatch for " + url)


def unpack(archive, folder):
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as z:
            z.extractall(folder)
        return
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            path = PurePosixPath(member.name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("Unsafe archive path")
            if not member.isfile():
                continue
            dst = folder.joinpath(*path.parts)
            dst.parent.mkdir(exist_ok=True, parents=True)
            with tar.extractfile(member) as src, dst.open("xb") as out:
                shutil.copyfileobj(src, out)
            dst.chmod(member.mode & 0o755)


def install(name):
    key = target()
    ext = ".zip" if os.name == "nt" else ".tar.gz"
    if name == "node" and key in NODE:
        stem = "node-v24.19.0-" + key
        url = "https://nodejs.org/dist/v24.19.0/"
        sha = NODE[key]
    elif name == "scrcpy" and key in SCRCPY:
        slug, sha = SCRCPY[key]
        stem = "scrcpy-" + slug + "-v5.1"
        url = "https://github.com/Genymobile/scrcpy/releases/download/v5.1/"
    else:
        raise RuntimeError("No pinned " + name + " archive for " + key)
    dest = ROOT / stem
    if dest.is_dir():
        return dest
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        archive = Path(tmp) / "download"
        download(url + stem + ext, sha, archive)
        unpack(archive, Path(tmp) / "out")
        (Path(tmp) / "out" / stem).rename(dest)
    return dest
