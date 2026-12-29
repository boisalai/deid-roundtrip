"""The originals facing their copies, and the folders a person chooses. Offline."""

import json
import os
import sys
import unicodedata

import pytest
from conftest import private
from test_review import names

from deid_roundtrip import documents, folder, locations
from deid_roundtrip.documents import compare, files_in
from deid_roundtrip.exchange import read_approved
from deid_roundtrip.folder import Folder, FolderError
from deid_roundtrip.masking import restore
from deid_roundtrip.review import Review, ReviewError

TEXT = "DOCUMENT FICTIF. Gilles ROUSSEAU vend à Lévis le lot 4 377 219."


@pytest.fixture
def dossier(tmp_path, monkeypatch) -> Folder:
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    source = tmp_path / "Originaux"
    (source / "Annexes").mkdir(parents=True)
    for name in ("Vente.txt", "Bail.md", "Annexes/Reçu.txt"):
        (source / name).write_text(f"{TEXT} {name}", encoding="utf-8")
    (source / "Budget.xlsx").write_bytes(b"PK")
    (source / ".DS_Store").write_bytes(b"")
    (source / "~$Vente.docx").write_bytes(b"")
    result = Folder("dossier_01")
    result.set_source(source)
    return result


def link(path, target) -> None:
    try:
        path.symlink_to(target, target_is_directory=True)
    except OSError:  # Windows asks for a special right
        pytest.skip("no symbolic link here")


def states(dossier: Folder) -> dict[str, str]:
    return {p.original.name: p.state for p in compare(dossier)}


def original(dossier: Folder, name: str):
    return next(p.original for p in compare(dossier) if p.original.name == name)


def approve(dossier: Folder, name: str) -> str:
    """Masks one document and approves it; returns its number."""
    copy = dossier.mask_document(original(dossier, name), names)
    Review(dossier, copy.path.stem).approve()
    return copy.path.stem


# --- What still matches -------------------------------------------------------------------


def test_from_no_copy_to_a_match(dossier):
    assert states(dossier) == {
        "Vente.txt": "none",
        "Bail.md": "none",
        "Reçu.txt": "none",
        "Budget.xlsx": "unreadable",
    }
    dossier.mask_document(original(dossier, "Vente.txt"), names)
    assert states(dossier)["Vente.txt"] == "review"
    Review(dossier, "document_1").approve()
    assert states(dossier)["Vente.txt"] == "match"
    assert compare(dossier)[-2].original.name == "Vente.txt"  # what is done comes last


def test_a_change_on_either_side_is_seen(dossier):
    first, second = approve(dossier, "Vente.txt"), approve(dossier, "Bail.md")
    original(dossier, "Vente.txt").write_text(TEXT + " Prix : 5 000 $.", encoding="utf-8")
    copy = dossier.approved / f"{second}.txt"
    copy.write_text(copy.read_text("utf-8").replace("[PERSONNE_1]", "Gilles"), encoding="utf-8")
    assert (states(dossier)["Vente.txt"], states(dossier)["Bail.md"]) == ("changed", "altered")

    # Masked again: the approved copy stays until the new one is approved.
    dossier.mask_document(original(dossier, "Vente.txt"), names, again=True)
    assert states(dossier)["Vente.txt"] == "review"
    assert "5 000" not in (dossier.approved / f"{first}.txt").read_text("utf-8")
    assert (dossier.approved / f"{first}.txt").exists()
    Review(dossier, first).approve()
    assert "[PRIX_1]" in (dossier.approved / f"{first}.txt").read_text("utf-8")
    assert states(dossier)["Vente.txt"] == "match"


def test_what_was_masked_by_hand_stays_masked_in_a_new_copy(dossier):
    """Even what the folder does not look for in the other documents: a word in lower case, a
    short number, a price that the rules do not see."""
    file = original(dossier, "Vente.txt")
    text = f"{TEXT} L'infirmière paie DEUX CENT QUATRE-VINGT-, app. 11."
    file.write_text(text, encoding="utf-8")
    name = dossier.mask_document(file, names).path.stem
    review = Review(dossier, name)
    review.mask("NUMERO", "infirmière")
    review.mask("PRIX", "DEUX CENT QUATRE-VINGT-")
    review.mask("NUMERO", "11")
    review.mask("NUMERO", "vend")
    expected = review.text
    review.approve()

    for _ in range(2):  # the second time, the last approval had nothing masked by hand
        copy = dossier.mask_document(file, names, again=True)
        assert copy.path.read_text("utf-8") == copy.masked.text == expected
        assert restore(expected, copy.masked.labels) == text
        Review(dossier, name).approve()


def test_a_value_shown_since_is_not_masked_by_hand_again(dossier):
    file = original(dossier, "Vente.txt")
    review = Review(dossier, dossier.mask_document(file, names).path.stem)
    review.mask("PERSONNE", "vend")
    review.approve()
    review = Review(dossier, dossier.mask_document(file, names, again=True).path.stem)
    assert "vend" not in review.text
    review.reveal("PERSONNE_2", mistake=True)
    review.approve()
    assert "vend" in dossier.mask_document(file, names, again=True).masked.text


def test_a_word_masked_by_hand_stays_readable_in_the_other_documents(dossier):
    review = Review(dossier, dossier.mask_document(original(dossier, "Vente.txt"), names).path.stem)
    review.mask("NUMERO", "vend")
    review.approve()
    assert "vend" in dossier.mask_document(original(dossier, "Bail.md"), names).masked.text


def test_an_old_copy_does_not_match_a_newer_original(dossier):
    """The original changed, a new copy was made, then deleted before its approval."""
    approve(dossier, "Vente.txt")
    file = original(dossier, "Vente.txt")
    before = file.read_bytes()
    file.write_text(TEXT + " Prix : 5 000 $.", encoding="utf-8")
    dossier.mask_document(file, names, again=True).path.unlink()
    assert states(dossier)["Vente.txt"] == "changed"
    file.write_bytes(before)
    assert states(dossier)["Vente.txt"] == "match"


def test_an_approval_made_before_the_register_kept_the_original(dossier):
    approve(dossier, "Vente.txt")
    line = json.loads(dossier.register_file.read_text("utf-8"))
    del line["original"]
    dossier.register_file.write_text(json.dumps(line) + "\n", "utf-8")
    assert states(dossier)["Vente.txt"] == "match"


@pytest.mark.parametrize(
    "cut", [b'{"document": "document_1", "appr', b'{"by": "Zo\xc3', b"12\n", b"{}\n"]
)
def test_a_damaged_line_of_the_register_does_not_block_the_folder(dossier, cut):
    first = approve(dossier, "Vente.txt")
    with dossier.register_file.open("ab") as stream:
        stream.write(cut)
    assert states(dossier)["Vente.txt"] == "match" and read_approved(dossier, first)
    second = approve(dossier, "Bail.md")  # its line does not land on the damaged one
    assert states(dossier)["Bail.md"] == "match" and read_approved(dossier, second)
    assert cut.strip() in dossier.register_file.read_bytes()  # nothing is erased


def test_an_approval_whose_line_is_damaged_is_not_an_approval(dossier):
    name = approve(dossier, "Vente.txt")
    dossier.register_file.write_bytes(dossier.register_file.read_bytes()[:-20])
    assert states(dossier)["Vente.txt"] == "altered"
    with pytest.raises(FolderError, match="not approved"):
        read_approved(dossier, name)


def test_an_original_that_moved_keeps_its_number(dossier, tmp_path):
    approve(dossier, "Vente.txt")
    file = original(dossier, "Vente.txt")
    file.rename(file.parent / "Annexes/Vente signée.txt")
    assert "Vente.txt" not in states(dossier) and states(dossier)["Vente signée.txt"] == "match"
    original(dossier, "Vente signée.txt").rename(tmp_path / "elsewhere.txt")
    assert states(dossier)["Vente signée.txt"] == "missing"


def test_a_copy_older_than_the_fingerprints_is_not_said_to_match(dossier):
    name = approve(dossier, "Vente.txt")
    table = dossier.read_table()
    del table.fingerprints[name]
    dossier.write_table(table)
    assert states(dossier)["Vente.txt"] == "untracked"


def test_accents_written_in_two_ways_name_the_same_file(dossier):
    path = original(dossier, "Reçu.txt")
    dossier.mask_document(path, names)
    table = dossier.read_table()
    table.documents["document_1"] = unicodedata.normalize("NFD", str(path))
    dossier.write_table(table)
    assert states(dossier)["Reçu.txt"] == "review" and len(compare(dossier)) == 4
    assert table.name_of(str(path)) == "document_1"


def test_a_document_masked_from_elsewhere_is_shown_too(dossier, tmp_path):
    other = tmp_path / "Ailleurs.txt"
    other.write_text(TEXT, encoding="utf-8")
    dossier.mask_document(other, names)
    assert states(dossier)["Ailleurs.txt"] == "review"


def test_too_many_files(dossier, monkeypatch):
    monkeypatch.setattr(documents, "MAX_FILES", 3)
    with pytest.raises(FolderError, match="more than 3 files"):
        compare(dossier)


def test_hidden_files_are_left_aside(dossier):
    assert not [f for f in files_in(original(dossier, "Vente.txt").parent) if f.name[0] in ".~"]


def test_a_correction_made_while_the_model_reads_is_kept(dossier):
    dossier.mask_document(original(dossier, "Vente.txt"), names)
    review = Review(dossier, "document_1")

    def slow(text):
        review.mask("NUMERO", "vend")
        return names(text)

    dossier.mask_document(original(dossier, "Bail.md"), slow)
    assert "[NUMERO_1]" in dossier.read_table().labels


# --- Where the copies may go --------------------------------------------------------------


def test_approved_copies_move_to_the_place_chosen(dossier, tmp_path):
    name = approve(dossier, "Vente.txt")
    usual, place = dossier.approved, tmp_path / "Copies"
    place.mkdir()
    dossier.set_copies(place)
    assert dossier.approved == place.resolve() / "dossier_01"
    assert [p.name for p in dossier.approved.iterdir()] == [f"{name}.txt"]
    assert not list(usual.iterdir()) and states(dossier)["Vente.txt"] == "match"
    assert private(dossier.approved)
    approve(dossier, "Bail.md")
    assert len(list(dossier.approved.iterdir())) == 2
    dossier.set_copies(dossier.path)  # back to the usual place, never next to the table
    assert dossier.approved == usual and len(list(usual.iterdir())) == 2


def test_a_place_that_something_watches_is_refused(dossier, tmp_path, monkeypatch):
    for mark, service in ((".git", "Git"), (".stfolder", "Syncthing")):
        place = tmp_path / service / "inside" / "deeper"
        place.mkdir(parents=True)
        (tmp_path / service / mark).mkdir()
        with pytest.raises(FolderError, match=f"{service} watches"):
            dossier.set_copies(place)
    cloud = tmp_path / "Bureau"
    cloud.mkdir()
    monkeypatch.setattr(locations, "in_icloud", lambda path: path == cloud.resolve())
    with pytest.raises(FolderError, match="iCloud watches"):
        dossier.set_copies(cloud)
    assert dossier.read_table().copies is None


def test_a_place_watched_since_is_refused_at_the_approval(dossier, tmp_path):
    place = tmp_path / "Copies"
    place.mkdir()
    dossier.set_copies(place)
    dossier.mask_document(original(dossier, "Vente.txt"), names)
    (place / ".git").mkdir()
    with pytest.raises((FolderError, ReviewError), match="Git watches"):
        Review(dossier, "document_1").approve()
    assert not list(dossier.approved.iterdir()) and not dossier.register_file.exists()


def test_the_folder_made_in_the_chosen_place_is_checked_too(dossier, tmp_path):
    """The copies go one level lower than the place chosen: that folder can be there already."""
    watched, place = tmp_path / "Watched", tmp_path / "Copies"
    (watched / "inside").mkdir(parents=True)
    (watched / ".stfolder").mkdir()
    (place / "dossier_01" / ".git").mkdir(parents=True)
    with pytest.raises(FolderError, match="Git watches"):
        dossier.set_copies(place)
    linked = tmp_path / "Linked"
    linked.mkdir()
    link(linked / "dossier_01", watched / "inside")
    with pytest.raises(FolderError, match="Syncthing watches"):
        dossier.set_copies(linked)
    (linked / "dossier_01").unlink()
    link(linked / "dossier_01", folder.ROOT / "dossier_02")
    with pytest.raises(FolderError, match="belongs to another folder"):
        dossier.set_copies(linked)
    assert dossier.read_table().copies is None


def test_a_folder_linked_since_is_refused_at_the_approval(dossier, tmp_path):
    place, watched = tmp_path / "Copies", tmp_path / "Watched"
    place.mkdir()
    (watched / ".git").mkdir(parents=True)
    dossier.set_copies(place)
    dossier.mask_document(original(dossier, "Vente.txt"), names)
    dossier.approved.rmdir()
    link(dossier.approved, watched)
    with pytest.raises(FolderError, match="Git watches"):
        Review(dossier, "document_1").approve()
    assert not list(watched.glob("*.txt")) and not dossier.register_file.exists()


@pytest.mark.parametrize("mark", [".git", ".stfolder"])
def test_no_real_value_is_written_where_something_watches(dossier, mark):
    """The table holds every real value: its own place is checked before each new one."""
    dossier.mask_document(original(dossier, "Vente.txt"), names)
    review = Review(dossier, "document_1")
    before = dossier.table_file.read_bytes()
    (folder.ROOT / mark).mkdir()
    refused = pytest.raises(FolderError, match="real values cannot be kept in")

    def never(text):
        raise AssertionError("the model must not read for nothing")

    with refused:
        dossier.mask_document(original(dossier, "Bail.md"), never)
    with refused:
        review.mask("NUMERO", "vend")
    with refused:
        review.approve()
    with refused:
        dossier.restore_text("[PERSONNE_1] signe.")
    with refused:
        Folder("dossier_02").set_source(original(dossier, "Vente.txt").parent)
    assert dossier.table_file.read_bytes() == before and not dossier.register_file.exists()
    assert not dossier.restored.exists() and not Folder("dossier_02").path.exists()
    assert states(dossier)["Vente.txt"] == "review"  # what is there can still be read


def test_a_linked_folder_of_the_tool_is_checked_where_it_leads(dossier, tmp_path):
    watched = tmp_path / "Watched"
    (watched / ".git").mkdir(parents=True)
    link(dossier.to_review, watched)
    with pytest.raises(FolderError, match="real values cannot be kept in"):
        dossier.mask_document(original(dossier, "Vente.txt"), names)
    assert not list(watched.glob("*.txt"))


def test_copies_and_originals_stay_apart(dossier, tmp_path):
    source = original(dossier, "Vente.txt").parent
    for place in (source, source / "Annexes"):
        with pytest.raises(FolderError, match="among the originals"):
            dossier.set_copies(place)
    approve(dossier, "Vente.txt")
    for place in (tmp_path, folder.ROOT, dossier.path, dossier.approved):
        with pytest.raises(FolderError, match="holds copies or tables"):
            dossier.set_source(place)
    scans = folder.ROOT / "scans"
    scans.mkdir()
    dossier.set_source(scans)  # a place for the texts of the OCR, with no table
    Folder("dossier_02").set_source(source)
    with pytest.raises(FolderError, match="belongs to another folder"):
        dossier.set_copies(folder.ROOT / "dossier_02")


def test_nothing_is_overwritten_when_the_copies_move(dossier, tmp_path):
    name = approve(dossier, "Vente.txt")
    place = tmp_path / "Copies"
    (place / "dossier_01").mkdir(parents=True)
    (place / "dossier_01" / f"{name}.txt").write_text("something else", encoding="utf-8")
    before = dossier.approved
    with pytest.raises(FolderError, match="already holds copies"):
        dossier.set_copies(place)
    assert dossier.approved == before and (before / f"{name}.txt").exists()


# --- Finding a folder ---------------------------------------------------------------------


def test_subfolders_without_the_hidden_ones(tmp_path):
    for name in ("b", "A", ".git", "Éric"):
        (tmp_path / name).mkdir()
    (tmp_path / "file.txt").touch()
    os.symlink(tmp_path / "b", tmp_path / "link")
    assert [p.name for p in locations.subfolders(tmp_path)] == ["A", "b", "Éric"]
    assert locations.subfolders(tmp_path / "nowhere") == []


def test_a_search_cannot_change_the_question(monkeypatch):
    asked = []

    class Answer:
        stdout = f"{locations.Path.home()}/Vente\n{locations.Path.home()}/Library/Vente\n"

    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(locations.subprocess, "run", lambda c, **_: asked.append(c) or Answer)
    assert locations.search("l'acte*") == [locations.Path.home() / "Vente"]
    assert "'*l\\'acte\\**'cd" in asked[0][-1]
    assert locations.search("  ") == [] and len(asked) == 1
