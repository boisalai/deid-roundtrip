import pytest

from deid_roundtrip import folder


@pytest.fixture(autouse=True)
def elsewhere(tmp_path, monkeypatch):
    """No test reads nor writes the real folder, nor depends on the language chosen in it."""
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
