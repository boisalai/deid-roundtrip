import sys
from pathlib import Path

import pytest

from deid_roundtrip import folder


@pytest.fixture(autouse=True)
def elsewhere(tmp_path, monkeypatch):
    """No test reads nor writes the real folder, nor depends on the language chosen in it."""
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")


def private(path: Path) -> bool:
    """Only its owner can read it. Windows has no such mode: Python sets the rights of a folder
    made with 0o700, and what it holds takes them."""
    return sys.platform == "win32" or path.stat().st_mode & 0o077 == 0
