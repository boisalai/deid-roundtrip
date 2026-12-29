"""The mask command, from the file to the copy. Offline: TestModel plays Qwen4."""

import json
import os

import pytest
from conftest import private
from pydantic_ai.exceptions import ModelConnectionError, ModelHTTPError
from pydantic_ai.models.test import TestModel

from deid_roundtrip import cli, documents, folder
from deid_roundtrip.folder import Folder
from deid_roundtrip.masking import Entity, IncompleteMasking, Labels, restore

DEED = "DOCUMENT FICTIF. Gilles ROUSSEAU vend le lot 4 377 219 à Lévis, pour 335 000,00 $.\n"
OTHER = "DOCUMENT FICTIF. Quittance de 335 000 $ à Gilles ROUSSEAU, pour le lot 4 377 220.\n"
OUTPUT = {
    "renseignements": [
        {"categorie": "PERSONNE", "texte": "Gilles ROUSSEAU"},
        {"categorie": "LIEU", "texte": "Lévis"},
    ]
}


@pytest.fixture(autouse=True)
def on_a_test_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    monkeypatch.setattr(cli, "build_model", lambda: TestModel(custom_output_args=OUTPUT))


@pytest.fixture
def deed(tmp_path):
    file = tmp_path / "Vente Rousseau.txt"
    file.write_text(DEED, encoding="utf-8")
    return file


def written() -> list[str]:
    return sorted(
        p.relative_to(folder.ROOT).as_posix()
        for p in folder.ROOT.rglob("*")
        if p.is_file() and (p.name != ".lock" or p.stat().st_size)  # it stays empty
    )


def test_mask_writes_the_copy_and_the_table(deed, capsys):
    cli.main(["mask", str(deed), "--folder", "dossier_01"])

    assert written() == ["dossier_01/table.json", "dossier_01/to_review/document_1.txt"]
    copy = (folder.ROOT / "dossier_01/to_review/document_1.txt").read_text(encoding="utf-8")
    assert copy == "DOCUMENT FICTIF. [PERSONNE_1] vend le lot [LOT_1] à [LIEU_1], pour [PRIX_1].\n"
    assert deed.read_text(encoding="utf-8") == DEED  # the original is not modified
    # The table on disk is enough to restore.
    assert restore(copy, Labels(Folder("dossier_01").read_table().labels)) == DEED
    # Neither the values nor the file name reach the screen.
    shown = "".join(capsys.readouterr())
    assert "document_1.txt" in shown and "4 passages" in shown
    assert "rousseau" not in shown.casefold()


def test_files_are_readable_by_their_owner_only(deed):
    cli.main(["mask", str(deed), "--folder", "dossier_01"])
    for path in (folder.ROOT, *folder.ROOT.rglob("*")):
        assert private(path), path


def test_documents_of_a_folder_share_their_labels(deed, tmp_path):
    other = tmp_path / "Quittance.txt"
    other.write_text(OTHER, encoding="utf-8")
    cli.main(["mask", str(deed), "--folder", "dossier_01"])
    cli.main(["mask", str(other), "--folder", "dossier_01"])
    copy = (folder.ROOT / "dossier_01/to_review/document_2.txt").read_text(encoding="utf-8")
    assert copy == "DOCUMENT FICTIF. Quittance de [PRIX_1b] à [PERSONNE_1], pour le lot [LOT_2].\n"
    # Another folder starts again: nothing links the two.
    cli.main(["mask", str(other), "--folder", "dossier_02"])
    assert "[LOT_1]" in (folder.ROOT / "dossier_02/to_review/document_1.txt").read_text()


def test_an_existing_copy_is_never_overwritten(deed):
    cli.main(["mask", str(deed), "--folder", "dossier_01"])
    copy = folder.ROOT / "dossier_01/to_review/document_1.txt"
    copy.write_text("corrected by hand", encoding="utf-8")
    with pytest.raises(SystemExit, match="already exists"):
        cli.main(["mask", str(deed), "--folder", "dossier_01"])
    assert copy.read_text(encoding="utf-8") == "corrected by hand"
    copy.unlink()
    cli.main(["mask", str(deed), "--folder", "dossier_01"])  # same document, same number
    assert written() == ["dossier_01/table.json", "dossier_01/to_review/document_1.txt"]


def test_nothing_is_written_when_the_model_fails(deed, monkeypatch):
    def fails(text, agent):
        raise ModelConnectionError("model", f"could not send: {text}")

    monkeypatch.setattr(documents, "detect_with_llm", fails)
    with pytest.raises(SystemExit) as stop:
        cli.main(["mask", str(deed), "--folder", "dossier_01"])
    assert "Nothing was written" in str(stop.value) and "ROUSSEAU" not in str(stop.value)
    assert not folder.ROOT.exists()


def test_the_command_says_when_the_memory_is_full(deed, monkeypatch):
    def fails(text, agent):
        raise ModelHTTPError(status_code=507, model_name="x", body={"message": "does not fit"})

    monkeypatch.setattr(documents, "detect_with_llm", fails)
    with pytest.raises(SystemExit, match="Nothing was written: not enough free memory"):
        cli.main(["mask", str(deed), "--folder", "dossier_01"])


def test_nothing_is_written_when_a_value_remains(deed):
    deed.write_text("lot 4 377 219, plan 4377219", encoding="utf-8")
    with pytest.raises(IncompleteMasking):
        Folder("dossier_01").mask_document(deed, lambda text: [Entity(4, 13, "LOT", "4377219")])
    assert written() == [] and not Folder("dossier_01").path.exists()


@pytest.mark.parametrize("name", ["../elsewhere", "a/b", "", ".", "dossier 01"])
def test_a_folder_stays_under_the_root(deed, name):
    with pytest.raises(SystemExit, match="folder name"):
        cli.main(["mask", str(deed), "--folder", name])


def test_unreadable_documents_are_refused(tmp_path):
    cases = {
        "deed.xlsx": (b"PK", "not read yet, only .docx, .md, .pdf, .txt"),
        "deed.pdf": (b"%PDF", "damaged, or protected by a password"),
        "deed.docx": (b"not a zip", "damaged, protected by a password"),
        "latin.txt": ("né à Lévis".encode("cp1252"), "UTF-8"),
        "empty.txt": (b" \n", "empty"),
        "masked.txt": (b"already [LOT_1]", "already contains"),
    }
    for name, (content, message) in cases.items():
        (tmp_path / name).write_bytes(content)
        with pytest.raises(SystemExit, match=message):
            cli.main(["mask", str(tmp_path / name), "--folder", "dossier_01"])
    with pytest.raises(SystemExit, match="cannot read"):
        cli.main(["mask", str(tmp_path / "absent.txt"), "--folder", "dossier_01"])
    assert written() == [] and not Folder("dossier_01").path.exists()


def test_a_damaged_table_stops_everything(deed):
    cli.main(["mask", str(deed), "--folder", "dossier_01"])
    table = folder.ROOT / "dossier_01/table.json"
    content = json.loads(table.read_text(encoding="utf-8"))
    content["labels"]["[PERSONNE_1]"]["category"] = "UNKNOWN"
    table.write_text(json.dumps(content), encoding="utf-8")
    (folder.ROOT / "dossier_01/to_review/document_1.txt").unlink()
    with pytest.raises(SystemExit, match="damaged") as stop:
        cli.main(["mask", str(deed), "--folder", "dossier_01"])
    assert "ROUSSEAU" not in str(stop.value)
    assert json.loads(table.read_text(encoding="utf-8")) == content


def test_the_library_never_looks_for_updates():
    assert "PYDANTIC_AI_NO_VERSION_CHECK" in os.environ
