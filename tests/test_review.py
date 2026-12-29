"""Reading, correcting and approving a copy. Offline: the rules and a list of names mask it."""

import hashlib
import json

import pytest
from conftest import private

from deid_roundtrip import cli, folder
from deid_roundtrip.folder import Folder
from deid_roundtrip.masking import Labels, combine, detect, entities_from_strings, restore
from deid_roundtrip.review import Review, ReviewError

DEED = (
    "DOCUMENT FICTIF. Gilles ROUSSEAU vend à Lévis, pour CENT MILLE DOLLARS (100 000 $), dont\n"
    "5 000 $ versés le 14 mars 2026. Solde : 100 000 $. Témoin : Anne DU-\nBOIS, puis Anne DUBOIS."
)


def names(text):
    return combine(
        text,
        detect(text),
        entities_from_strings(text, [("PERSONNE", "Gilles ROUSSEAU"), ("LIEU", "Lévis")])[0],
    )


@pytest.fixture
def dossier(tmp_path, monkeypatch) -> Folder:
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    source = tmp_path / "Vente Rousseau.txt"
    source.write_text(DEED, encoding="utf-8")
    result = Folder("dossier_01")
    result.mask_document(source, names)
    return result


def register(dossier: Folder) -> list[dict]:
    lines = dossier.register_file.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines]


def type_commands(monkeypatch, *commands: str) -> None:
    waiting = iter(commands)

    def answer(prompt):
        try:
            return next(waiting)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", answer)


# --- Corrections --------------------------------------------------------------------------


def test_mask_a_missed_name_in_every_spelling(dossier):
    review = Review(dossier, "document_1")
    assert "Anne" in review.text
    assert review.mask("PERSONNE", "anne dubois") == ["[PERSONNE_2]", "[PERSONNE_2]"]
    assert "Anne" not in review.text and "BOIS" not in review.text
    # The label is in the table at once: the copy can be restored.
    restored = restore(review.text, Labels(dossier.read_table().labels))
    assert restored == DEED.replace("DU-\nBOIS", "DUBOIS")


def test_a_name_selected_where_the_line_cuts_it(dossier):
    review = Review(dossier, "document_1")
    review.text += " Rue des Pins-\nGris, rue des Pins-Gris."
    assert review.mask("PERSONNE", "Anne DU-\nBOIS") == ["[PERSONNE_2]", "[PERSONNE_2]"]
    assert review.mask("LIEU", "Rue des Pins-\nGris") == ["[LIEU_2]", "[LIEU_2]"]


def test_a_passage_masked_by_hand_gets_the_label_of_its_value(dossier):
    review = Review(dossier, "document_1")
    review.text += " Reste cent mille dollars, le 2026-03-14, lot 7."
    assert review.mask("PRIX", "cent mille dollars") == ["[PRIX_1c]"]
    assert review.mask("DATE", "2026-03-14") == ["[DATE_1b]"]
    assert review.mask("LOT", "7") == ["[LOT_1]"]


def test_a_passage_cut_by_a_page_header(dossier):
    review = Review(dossier, "document_1")
    review.text += "\nle prix de DEUX CENT QUATRE-VINGT-\n\nMinute"
    review.mask("PRIX", "DEUX CENT QUATRE-VINGT-")
    assert review.text.endswith("le prix de [PRIX_3]\n\nMinute")


def test_mask_refuses_what_it_cannot_do(dossier):
    review = Review(dossier, "document_1")
    before = review.text
    for passage in ("Gilles ROUSSEAU", "PERSONNE", "témoi"):  # masked, in a label, part of a word
        with pytest.raises(ReviewError, match="not in the copy"):
            review.mask("PERSONNE", passage)
    with pytest.raises(ReviewError, match="contains a label"):
        review.mask("PERSONNE", "[PERSONNE_1] vend")
    assert review.text == before and review.masked == []


def test_reveal_shows_every_form_of_a_value(dossier):
    review = Review(dossier, "document_1")
    assert review.reveal("PRIX_1b") == 2
    assert "CENT MILLE DOLLARS (100 000 $)" in review.text and "Solde : 100 000 $" in review.text
    assert "[PRIX_2]" in review.text  # the other price stays masked
    assert review.reveal("[LIEU_1]") == 1
    assert review.revealed == ["[PRIX_1]", "[PRIX_1b]", "[LIEU_1]"]


def test_a_name_is_shown_only_if_masked_by_mistake(dossier):
    review = Review(dossier, "document_1")
    with pytest.raises(ReviewError, match="once confirmed as a mistake"):
        review.reveal("PERSONNE_1")
    assert "ROUSSEAU" not in review.text and not review.corrected
    assert review.reveal("PERSONNE_1", mistake=True) == 1
    assert "Gilles ROUSSEAU vend" in review.text and review.revealed == ["[PERSONNE_1]"]
    assert review.hide("PERSONNE_1") == ["[PERSONNE_1]"] and "ROUSSEAU" not in review.text


def test_an_address_or_a_number_is_never_revealed(dossier, tmp_path):
    source = tmp_path / "Note.txt"
    source.write_text("DOCUMENT FICTIF. Appelle le 418 555-0142.", encoding="utf-8")
    dossier.mask_document(source, detect)
    review = Review(dossier, "document_2")
    with pytest.raises(ReviewError, match="always stays masked"):
        review.reveal("TELEPHONE_1", mistake=True)
    with pytest.raises(ReviewError, match="not in the copy"):
        review.reveal("PRIX_9")
    assert "ROUSSEAU" not in review.text


def test_a_value_shown_then_masked_again_is_not_noted_as_shown(dossier):
    review = Review(dossier, "document_1")
    review.reveal("LIEU_1")
    assert review.mask("LIEU", "Lévis") == ["[LIEU_1]"]
    assert review.revealed == [] and review.masked == ["[LIEU_1]"]


def mask_again(dossier, tmp_path, name: str, detector=detect) -> str:
    """Another document of the folder, where only the memory can find the name."""
    source = tmp_path / name
    source.write_text("DOCUMENT FICTIF. Gilles ROUSSEAU signe.", encoding="utf-8")
    return dossier.mask_document(source, detector).path.read_text("utf-8")


def test_the_folder_no_longer_looks_for_a_name_masked_by_mistake(dossier, tmp_path):
    assert "[PERSONNE_1]" in mask_again(dossier, tmp_path, "a.txt")
    review = Review(dossier, "document_1")
    review.reveal("PERSONNE_1", mistake=True)
    assert "[PERSONNE_1]" in mask_again(dossier, tmp_path, "b.txt")  # not approved: no effect
    review.approve()
    assert "[PERSONNE_1]" in dossier.read_table().labels  # its number is never given again
    assert register(dossier)[-1]["revealed"] == ["[PERSONNE_1]"]
    assert "Gilles ROUSSEAU signe" in mask_again(dossier, tmp_path, "c.txt")
    # The model can still find it. Once that copy is approved, the folder looks for it again.
    assert "[PERSONNE_1]" in mask_again(dossier, tmp_path, "d.txt", names)
    Review(dossier, "document_5").approve()
    assert dossier.read_table().mistakes == []
    assert "[PERSONNE_1]" in mask_again(dossier, tmp_path, "e.txt")


def test_a_place_left_readable_is_not_a_mistake(dossier):
    review = Review(dossier, "document_1")
    review.reveal("LIEU_1")
    review.approve()
    assert dossier.read_table().mistakes == []


def test_undo_takes_back_the_text_and_the_table(dossier):
    review = Review(dossier, "document_1")
    text, table = review.text, dossier.read_table()
    review.mask("NUMERO", "témoin")
    review.reveal("LIEU_1")
    assert review.corrected
    review.undo()
    assert "[LIEU_1]" in review.text and review.revealed == []
    review.undo()
    # Otherwise "témoin" would be masked in every next document of the folder.
    assert (review.text, review.masked, dossier.read_table()) == (text, [], table)
    assert not review.corrected
    with pytest.raises(ReviewError, match="nothing to undo"):
        review.undo()


def test_undo_keeps_a_label_that_another_copy_uses(dossier, tmp_path):
    review = Review(dossier, "document_1")
    review.mask("PERSONNE", "Anne DUBOIS")
    other = tmp_path / "other.txt"
    other.write_text("DOCUMENT FICTIF. Anne Dubois signe.", encoding="utf-8")
    copy = dossier.mask_document(other, names)
    assert "[PERSONNE_2]" in copy.masked.text
    review.undo()
    assert "Anne" in review.text and "[PERSONNE_2]" in dossier.read_table().labels


def test_hide_masks_every_form_again(dossier):
    review = Review(dossier, "document_1")
    before = review.text
    review.reveal("PRIX_1")
    assert sorted(review.hide("PRIX_1b")) == ["[PRIX_1]", "[PRIX_1b]"]
    assert review.text == before and review.revealed == []
    review.undo()  # one correction, one step back
    assert "100 000 $" in review.text and review.revealed == ["[PRIX_1]", "[PRIX_1b]"]
    with pytest.raises(ReviewError, match="not shown"):
        review.hide("LIEU_1")


def test_count_changes_nothing(dossier):
    review = Review(dossier, "document_1")
    before = review.text, dossier.read_table()
    assert review.count("anne dubois") == 2 and review.count("Témoin") == 1
    assert review.count("Gilles ROUSSEAU") == review.count("[PERSONNE_1]") == review.count(" ") == 0
    assert (review.text, dossier.read_table()) == before and not review.corrected


# --- Approval -----------------------------------------------------------------------------


def test_approve_moves_the_copy_and_adds_one_line(dossier, tmp_path, monkeypatch, capsys):
    type_commands(
        monkeypatch, "mask PERSONNE Anne DUBOIS", "reveal LIEU_1", "show", "", "help", "approve"
    )
    cli.main(["approve", "document_1", "--folder", "dossier_01"])

    approved = dossier.approved / "document_1.txt"
    text = approved.read_text(encoding="utf-8")
    assert "Lévis" in text and "Anne" not in text
    assert not (dossier.to_review / "document_1.txt").exists()
    (line,) = register(dossier)
    assert line.pop("approved_at") and line.pop("by")
    assert line == {
        "document": "document_1",
        "original": hashlib.sha256((tmp_path / "Vente Rousseau.txt").read_bytes()).hexdigest(),
        "masked": ["[PERSONNE_2]"],
        "revealed": ["[LIEU_1]"],
        "sha256": hashlib.sha256(approved.read_bytes()).hexdigest(),
    }
    # No real value in the register, not even one shown in the copy.
    raw = dossier.register_file.read_text(encoding="utf-8")
    assert not [v for v in ("Lévis", "DUBOIS", "ROUSSEAU", "Rousseau", "100 000") if v in raw]
    assert "Masked 2 time(s): [PERSONNE_2]" in capsys.readouterr().out
    for path in (dossier.approved, approved, dossier.register_file):
        assert private(path)


def test_an_approved_document_is_not_masked_again(dossier, tmp_path):
    Review(dossier, "document_1").approve()
    with pytest.raises(folder.FolderError, match="already exists"):
        dossier.mask_document(tmp_path / "Vente Rousseau.txt", names)
    with pytest.raises(ReviewError, match="no copy is waiting"):
        Review(dossier, "document_1")


@pytest.mark.parametrize("last", ["quit", None])  # None: Ctrl-D
def test_quitting_approves_nothing(dossier, monkeypatch, capsys, last):
    before = (dossier.to_review / "document_1.txt").read_text(encoding="utf-8")
    type_commands(monkeypatch, "mask PERSONNE Anne DUBOIS", *([last] if last else []))
    cli.main(["approve", "document_1", "--folder", "dossier_01"])
    assert (dossier.to_review / "document_1.txt").read_text(encoding="utf-8") == before
    assert not dossier.approved.exists() and not dossier.register_file.exists()
    assert "Not approved" in capsys.readouterr().out


def test_a_copy_that_changed_during_the_review_is_not_approved(dossier):
    review = Review(dossier, "document_1")
    review.file.write_text("something else", encoding="utf-8")
    with pytest.raises(ReviewError, match="changed during the review"):
        review.approve()
    assert not dossier.approved.exists() and not dossier.register_file.exists()


def test_a_wrong_command_changes_nothing(dossier, monkeypatch, capsys):
    type_commands(monkeypatch, "mask NOM Anne", "mask PERSONNE", "reveal", "aprove", "reveal X_1")
    cli.main(["approve", "document_1", "--folder", "dossier_01"])
    assert capsys.readouterr().out.count("Refused") == 3
    assert not dossier.approved.exists()


def test_approving_before_masking_says_what_to_do(dossier):
    with pytest.raises(SystemExit, match="Mask a document first: .* deid mask .* dossier_02"):
        cli.main(["approve", "document_1", "--folder", "dossier_02"])


@pytest.mark.parametrize("name", ["document_9", "../table", "table"])
def test_only_a_waiting_copy_can_be_reviewed(dossier, name):
    with pytest.raises(SystemExit, match="waiting: document_1"):
        cli.main(["approve", name, "--folder", "dossier_01"])


def test_masking_another_document_during_a_review_loses_nothing(dossier, tmp_path):
    review = Review(dossier, "document_1")
    other = tmp_path / "other.txt"
    other.write_text("DOCUMENT FICTIF. Lot 4 377 219.", encoding="utf-8")
    dossier.mask_document(other, names)
    review.mask("PERSONNE", "Anne DUBOIS")
    review.approve()
    table = dossier.read_table()
    assert {"[LOT_1]", "[PERSONNE_2]"} <= set(table.labels) and len(table.documents) == 2
