"""Zip a distribution folder and check that the exe inside the zip matches the built one.

Used by build.ps1:  python packaging/make_zip.py <package folder> <zip path> <exe in dist>
Python's zipfile writes UTF-8 entry names, so the Thai read-me file name survives (Compress-Archive on
Windows PowerShell 5.1 does not reliably).
"""

from __future__ import annotations

import hashlib
import sys
import zipfile
from pathlib import Path


def make_zip(src: Path, dst: Path) -> None:
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(src.iterdir()):
            if f.is_file():
                z.write(f, f"{src.name}/{f.name}")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main(argv: list[str]) -> int:
    src, dst, exe = Path(argv[0]), Path(argv[1]), Path(argv[2])
    make_zip(src, dst)
    with zipfile.ZipFile(dst) as z:
        for info in z.infolist():
            print(f"  {info.file_size:>12,}  {info.filename}")
        entry = next(n for n in z.namelist() if n.endswith("/" + exe.name))
        inner = sha256(z.read(entry))
    outer = sha256(exe.read_bytes())
    print(f"SHA-256 in zip : {inner}")
    print(f"SHA-256 dist   : {outer}")
    return 0 if inner == outer else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
