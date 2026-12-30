"""Reproduce the macOS distribution ZIP without editing the signed application."""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import plistlib
import stat
import subprocess
import tempfile
from zipfile import ZipFile, ZipInfo

APP = Path(__file__).resolve().parents[1] / "SignMyIPA.app"
PROGRAM = "Contents/MacOS/SignMyIPA"
FILES = {
    "Contents/Info.plist": "f742d73d5258f5d430e4bd851c7c7124ec823d12e94911d46697bbdf0885618e",
    PROGRAM: "72f180cbe5fee7846e37c595a47bcaf63f0d1aa2b7e44f0cf7f974d7a844c228",
    "Contents/Resources/SignMyIPA.icns": "88d0abf59be68f825ec4f278dae26965e6bc72762ea4c83134b2196db5f461a1",
    "Contents/_CodeSignature/CodeResources": "41b6b3af1dcbf4fe23b3a4d2121a29389a30b2be48f860b0ea06e2e9af900942",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(app: Path) -> None:
    if app.is_symlink() or not app.is_dir():
        raise ValueError("Expected a plain application directory")
    dirs = {str(parent) for file in FILES for parent in Path(file).parents} - {"."}
    entries = {p.relative_to(app).as_posix(): p for p in app.rglob("*")}
    if entries.keys() != dirs | FILES.keys():
        raise ValueError("Unexpected or missing bundle entries")
    for name, path in entries.items():
        if path.is_symlink():
            raise ValueError(f"Unexpected link at {name}")
        if name in dirs:
            if not path.is_dir():
                raise ValueError(f"Missing directory at {name}")
        elif not path.is_file() or digest(path) != FILES[name]:
            raise ValueError(f"File does not match the original build at {name}")
    if not (app / PROGRAM).stat().st_mode & stat.S_IXUSR:
        raise ValueError("Missing executable bit")
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    if (
        info.get("CFBundleIdentifier") != "SignMyIPA"
        or info.get("CFBundleExecutable") != "SignMyIPA"
    ):
        raise ValueError("Unexpected application identity")
    subprocess.run(
        ["/usr/bin/codesign", "--verify", "--deep", "--strict", app], check=True
    )


def package(output: Path) -> None:
    output = output.absolute()
    if output.is_symlink() or output.exists() or APP in output.resolve().parents:
        raise ValueError("Choose a new file outside the bundle")
    verify(APP)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        archive = Path(temp) / "release.zip"
        # Stored entries, explicit modes and a fixed timestamp keep the result
        # independent of umask, checkout times, compression libraries and xattrs.
        with ZipFile(archive, "x") as z:
            for path in [APP, *sorted(APP.rglob("*"))]:
                directory = path.is_dir()
                name = path.relative_to(APP.parent).as_posix()
                entry = ZipInfo(
                    name + ("/" if directory else ""), (1980, 1, 1, 0, 0, 0)
                )
                entry.create_system = 3
                mode = (
                    stat.S_IFDIR | 0o755
                    if directory
                    else stat.S_IFREG | (0o755 if path == APP / PROGRAM else 0o644)
                )
                entry.external_attr = (mode << 16) | (0x10 if directory else 0)
                z.writestr(entry, b"" if directory else path.read_bytes())
        extracted = Path(temp) / "unpacked"
        subprocess.run(["/usr/bin/ditto", "-x", "-k", archive, extracted], check=True)
        verify(extracted / APP.name)
        # A concurrent packager must never replace a previously published file.
        os.link(archive, output)
    print(f"{digest(output)}  {output.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    package(parser.parse_args().output)
