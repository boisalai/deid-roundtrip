"""What goes to an AI, and what comes back. Offline, fictitious data."""

import pytest
from test_review import DEED, dossier, names  # noqa: F401 (dossier is a fixture)

from deid_roundtrip.exchange import INSTRUCTION, compose, prepare_question, read_approved
from deid_roundtrip.folder import FolderError
from deid_roundtrip.masking import LabelConflict, detect, entities_from_strings
from deid_roundtrip.models import Settings, write_settings
from deid_roundtrip.review import Review


@pytest.fixture
def approved(dossier):  # noqa: F811
    Review(dossier, "document_1").approve()
    return dossier


def masked(folder, question: str, **options) -> str:
    return prepare_question(folder, question, detect(question), **options).text


# --- The question -------------------------------------------------------------------------


def test_a_question_takes_the_labels_of_the_folder(approved):
    text = masked(approved, "Gilles Rousseau peut-il vendre pour 100 000 $ ?")
    assert "Rousseau" not in text and "100 000" not in text
    assert "[PERSONNE_1" in text and "[PRIX_1" in text


def test_nothing_is_written_while_the_question_is_prepared(approved):
    before = approved.table_file.read_bytes()
    assert "[TELEPHONE_1]" in masked(approved, "Appelle le 418 555-0142.")
    assert approved.table_file.read_bytes() == before


@pytest.mark.parametrize("typed", ["[PERSONNE_1]", "PERSONNE_1"])
def test_a_label_can_be_typed_in_the_question(approved, typed):
    assert masked(approved, f"Qui est {typed} ?") == "Qui est [PERSONNE_1] ?"


def test_a_label_of_another_folder_is_refused(approved):
    with pytest.raises(LabelConflict):
        masked(approved, "Qui est [PERSONNE_99] ?")


def test_words_masked_by_hand_in_the_question(approved):
    text = masked(approved, "Le chalet du lac Bleu.", by_hand=[("LIEU", "lac Bleu")])
    assert text.startswith("Le chalet du [LIEU_") and "Bleu" not in text


def test_a_price_that_the_copy_shows_stays_readable(dossier):  # noqa: F811
    review = Review(dossier, "document_1")
    review.reveal("PRIX_1")
    review.approve()
    question = "Pourquoi 100 000 $ ?"
    assert masked(dossier, question, documents=["document_1"]) == question
    assert "100 000" not in masked(dossier, question)  # the copy is not given: masked
    assert masked(dossier, question, readable=[("PRIX", "100 000 $")]) == question


def test_a_name_masked_by_mistake_in_the_question(approved):
    question = "Gilles Rousseau et Rousseau, est-ce la même personne ?"
    both = [("PERSONNE", "Gilles Rousseau"), ("PERSONNE", "Rousseau")]
    found = entities_from_strings(question, both)[0]
    text = prepare_question(approved, question, found).text
    assert text == "[PERSONNE_1] et [PERSONNE_1b], est-ce la même personne ?"
    text = prepare_question(approved, question, found, readable=both[:1]).text
    assert text == "Gilles Rousseau et [PERSONNE_1b], est-ce la même personne ?"
    assert prepare_question(approved, question, found, readable=both).text == question


def test_a_name_that_the_copy_shows_stays_readable(dossier):  # noqa: F811
    review = Review(dossier, "document_1")
    review.reveal("PERSONNE_1", mistake=True)
    review.approve()
    question = "Que vend Gilles Rousseau ?"
    found = entities_from_strings(question, [("PERSONNE", "Gilles Rousseau")])[0]
    assert prepare_question(dossier, question, found, ["document_1"]).text == question
    assert "[PERSONNE_1]" in prepare_question(dossier, question, found).text


# --- The message --------------------------------------------------------------------------


def test_the_message_holds_the_question_the_instruction_and_the_copy(approved):
    message = compose(approved, "Résume cet acte.", ["document_1"])
    copy = read_approved(approved, "document_1").strip()
    assert message == f"Résume cet acte.\n\n{INSTRUCTION}\n\n--- document_1 ---\n\n{copy}\n"
    assert "ROUSSEAU" not in message.upper()


def test_no_instruction_without_a_label(approved):
    assert compose(approved, "Bonjour.", []) == "Bonjour.\n"


def test_the_instruction_follows_the_language_of_the_window(approved):
    write_settings(Settings(language="en"))
    message = compose(approved, "Sum up this deed.", ["document_1"])
    assert "Instruction: this message holds labels" in message and "Consigne" not in message


def test_only_an_approved_copy_leaves(dossier):  # noqa: F811
    with pytest.raises(FolderError, match="not approved"):
        compose(dossier, "Résume.", ["document_1"])
    with pytest.raises(FolderError, match="not approved"):
        compose(dossier, "Résume.", ["../table"])
    copy = Review(dossier, "document_1").approve()
    copy.write_text(copy.read_text("utf-8") + "Gilles Rousseau", encoding="utf-8")
    with pytest.raises(FolderError, match="changed since its approval"):
        compose(dossier, "Résume.", ["document_1"])


# --- The answer ---------------------------------------------------------------------------


def test_a_pasted_answer_gets_the_next_number(approved):
    first, second = (approved.restore_text("Vendeur : [PERSONNE_1].") for _ in range(2))
    assert (first.path.name, second.path.name) == ("answer_1.md", "answer_2.md")
    assert "ROUSSEAU" in first.path.read_text("utf-8").upper()
