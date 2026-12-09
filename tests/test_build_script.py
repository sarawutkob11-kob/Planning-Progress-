"""T55: build.ps1 checks by reading the script only (the build itself is never run by the tests)."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "build.ps1"
BUILD_REQ = ROOT / "requirements-build.txt"


def _text() -> str:
    # raises if the file is not pure ASCII (PS 5.1, no BOM); CRLF after a git checkout is fine
    return SCRIPT.read_bytes().decode("ascii").replace("\r\n", "\n")


def test_script_is_ascii():
    assert _text()


def test_readme_must_be_the_only_txt():
    s = _text()
    assert "Select-Object -First 1" not in s
    assert '-Filter "*.txt"' in s
    assert "$readmes.Count -ne 1" in s
    assert "Expected exactly one read-me .txt" in s
    assert not re.search(r"[^\x00-\x7f]", s)            # the Thai read-me name is not hardcoded


def test_nobuild_usage_is_with_the_other_examples():
    head = _text().split("param(", 1)[0].splitlines()
    usage = [i for i, line in enumerate(head) if line.startswith("#   .\\build.ps1")]
    assert len(usage) == 4 and usage == list(range(usage[0], usage[0] + 4))
    assert "-NoBuild" in head[usage[-1]]


def test_else_block_is_indented():
    s = _text()
    block = s.split("else {\n", 1)[1].split("\n}\n", 1)[0]
    lines = [line for line in block.splitlines() if line.strip()]
    assert lines and all(line.startswith("    ") for line in lines)


def test_pyinstaller_is_pinned_and_script_only_reads_the_pin():
    pins = [line for line in BUILD_REQ.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    assert len(pins) == 1 and re.fullmatch(r"pyinstaller==\d+\.\d+(\.\d+)?", pins[0])
    s = _text()
    assert "requirements-build.txt" in s
    assert not re.search(r"^\s*&\s*\$py\s+-m\s+pip\s+install", s, re.M)   # never installs packages
