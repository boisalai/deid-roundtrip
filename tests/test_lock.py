"""Two programs on the same folder at once: the window and a command, or two windows."""

import subprocess
import sys
import time

import pytest

from deid_roundtrip import folder
from deid_roundtrip.folder import Folder, FolderError
from deid_roundtrip.masking import Labels, entities_from_strings, restore
from deid_roundtrip.review import Review, ReviewError
from deid_roundtrip.window import Bridge

# Each program masks its own documents; every document has its own name to mask.
MASKING = """
import sys, time
from pathlib import Path
from deid_roundtrip import folder
from deid_roundtrip.masking import entities_from_strings
root, mine = Path(sys.argv[1]), sys.argv[2]
folder.ROOT = root / "Depersonnalisation"
(root / f"ready_{mine}").touch()
while not (root / "go").exists():
    time.sleep(0.001)
for source in sorted(root.glob(f"{mine}_*.txt")):
    name = source.read_text("utf-8").split()[1]
    detector = lambda text: entities_from_strings(text, [("PERSONNE", name)])[0]
    folder.Folder("dossier_01").mask_document(source, detector)
"""

HOLDING = """
import sys, time
from pathlib import Path
from deid_roundtrip import folder
folder.ROOT = Path(sys.argv[1]) / "Depersonnalisation"
with folder.table_lock():
    print("held", flush=True)
    time.sleep(60)
"""


def start(script: str, *args: object) -> subprocess.Popen:
    command = [sys.executable, "-c", script, *map(str, args)]
    return subprocess.Popen(command, stdout=subprocess.PIPE, text=True)


@pytest.fixture
def held(tmp_path):
    """Another program that writes in the folders, and does not finish."""
    program = start(HOLDING, tmp_path)
    assert program.stdout.readline().strip() == "held"
    yield program
    program.kill()
    program.communicate()


def person(text: str, *names: str):
    return entities_from_strings(text, [("PERSONNE", name) for name in names])[0]


def test_two_programs_masking_at_once_lose_nothing(tmp_path):
    letters, originals = "bcdfghjklmnprstv", {}
    for i, mine in enumerate(("a", "b", "c")):
        for j in range(12):
            source = tmp_path / f"{mine}_{j:02}.txt"
            source.write_text(f"Mme Z{letters[i]}o{letters[j]}ard signe.", "utf-8")
            originals[str(source.resolve())] = source.read_text("utf-8")
    programs = [start(MASKING, tmp_path, mine) for mine in ("a", "b", "c")]
    limit = time.monotonic() + 30
    while len(list(tmp_path.glob("ready_*"))) < 3 and time.monotonic() < limit:
        time.sleep(0.01)
    (tmp_path / "go").touch()
    for program in programs:
        program.communicate(timeout=60)
        assert program.returncode == 0
    dossier = Folder("dossier_01")
    table = dossier.read_table()
    assert len(table.documents) == len(table.labels) == len(originals)
    for name, original in table.documents.items():
        copy = (dossier.to_review / f"{name}.txt").read_text("utf-8")
        assert restore(copy, Labels(table.labels)) == originals[original]


def test_a_busy_folder_refuses_then_works_again(tmp_path, held, monkeypatch):
    monkeypatch.setattr(folder, "LOCK_WAIT", 0.2)
    source = tmp_path / "acte.txt"
    source.write_text("Mme Rousseau signe.", "utf-8")
    dossier = Folder("dossier_01")
    with pytest.raises(FolderError, match="another window or command"):
        dossier.mask_document(source, lambda t: person(t, "Rousseau"))
    assert not dossier.path.exists()
    held.kill()  # even stopped in the middle, a program leaves nothing locked
    held.wait()
    dossier.mask_document(source, lambda t: person(t, "Rousseau"))
    assert (dossier.to_review / "document_1.txt").exists()


def test_a_busy_folder_keeps_the_corrections(tmp_path, monkeypatch):
    monkeypatch.setattr(folder, "LOCK_WAIT", 0.2)
    source = tmp_path / "acte.txt"
    source.write_text("Mme Rousseau et Anne Dubois signent.", "utf-8")
    Folder("dossier_01").mask_document(source, lambda t: person(t, "Rousseau"))
    bridge = Bridge("dossier_01")
    bridge.open("document_1")
    bridge.mask("PERSONNE", "Anne Dubois")
    program = start(HOLDING, tmp_path)
    assert program.stdout.readline().strip() == "held"
    refused = bridge.approve("dossier_01", "document_1")["refused"]
    program.kill()
    program.communicate()
    assert refused.startswith("Une autre fenêtre ou une commande")
    assert bridge.approve("dossier_01", "document_1")["approved_now"] == "document_1"
    assert "Dubois" not in (Folder("dossier_01").approved / "document_1.txt").read_text("utf-8")


def test_a_label_taken_back_by_another_review_blocks_the_approval(tmp_path):
    """Two reviews mask the same name; the first one takes its label back, and the number goes to
    someone else. The second copy would give the wrong person."""
    dossier = Folder("dossier_01")
    for name in ("un", "deux"):
        source = tmp_path / f"{name}.txt"
        source.write_text("Mme Rousseau, Anne Dubois et Luc Morin signent.", "utf-8")
        dossier.mask_document(source, lambda t: person(t, "Rousseau"))
    first, second = Review(dossier, "document_1"), Review(dossier, "document_2")
    first.mask("PERSONNE", "Anne Dubois")
    second.mask("PERSONNE", "Anne Dubois")
    first.undo()
    with pytest.raises(ReviewError, match="the table changed"):
        second.approve()
    first.mask("PERSONNE", "Luc Morin")
    with pytest.raises(ReviewError, match="the table changed"):
        second.approve()
    assert not (dossier.approved / "document_2.txt").exists()
    first.approve()


def test_the_same_when_the_name_was_shown_again(tmp_path):
    dossier = Folder("dossier_01")
    for name in ("un", "deux"):
        source = tmp_path / f"{name}.txt"
        source.write_text("Mme Rousseau et Anne Dubois signent.", "utf-8")
        dossier.mask_document(source, lambda t: person(t, "Rousseau"))
    first, second = Review(dossier, "document_1"), Review(dossier, "document_2")
    first.mask("PERSONNE", "Anne Dubois")
    second.reveal(second.mask("PERSONNE", "Anne Dubois")[0], mistake=True)
    first.undo()
    with pytest.raises(ReviewError, match="the table changed"):
        second.approve()
    assert not dossier.register_file.exists()  # refused before anything is written
    second.undo()
    second.undo()
    second.approve()
