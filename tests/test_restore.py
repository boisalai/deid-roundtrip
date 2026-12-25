"""Putting the real values back in an answer. Offline."""

import pytest

from deid_roundtrip import cli, folder
from deid_roundtrip.folder import Folder
from deid_roundtrip.masking import Labels, mask, restorable
from deid_roundtrip.review import Review

DEED = "DOCUMENT FICTIF. Le lot 4 377 219 est vendu CENT MILLE DOLLARS (100 000 $), soit 100 000 $."


@pytest.fixture
def dossier(tmp_path, monkeypatch) -> Folder:
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    source = tmp_path / "deed.txt"
    source.write_text(DEED, encoding="utf-8")
    result = Folder("dossier_01")
    result.mask_document(source, lambda text: mask(text).entities)
    return result


def answer(tmp_path, text: str, name: str = "answer.md") -> str:
    file = tmp_path / name
    file.write_text(text, encoding="utf-8")
    return str(file)


def restore(file: str, name: str = "dossier_01") -> None:
    cli.main(["restore", file, "--folder", name])


def test_the_real_values_come_back_in_a_new_file(dossier, tmp_path, capsys):
    text = "**[LOT_1]** : prix de [PRIX_1], ou PRIX_1b.\n"
    file = answer(tmp_path, text)
    restore(file)
    restored = dossier.restored / "answer.md"
    assert restored.read_text(encoding="utf-8") == (
        "**4 377 219** : prix de CENT MILLE DOLLARS (100 000 $), ou 100 000 $.\n"
    )
    assert (tmp_path / "answer.md").read_text(encoding="utf-8") == text  # only read
    assert restored.stat().st_mode & 0o077 == dossier.restored.stat().st_mode & 0o077 == 0
    shown = capsys.readouterr().out
    assert "Labels replaced: 3" in shown and "Left as they are" not in shown
    assert "4 377 219" not in shown and "100 000" not in shown


def test_masked_approved_then_restored_is_the_original(dossier):
    approved = Review(dossier, "document_1").approve()
    restore(str(approved))
    assert (dossier.restored / "document_1.txt").read_text(encoding="utf-8") == DEED


def test_unknown_and_altered_labels_are_reported_never_guessed(dossier, tmp_path, capsys):
    altered = ["[LOT_9]", "[PRIX_1c]", "[LOT 1]", "[lot_1]", "[VENDEUR_1]"]
    restore(answer(tmp_path, "[LOT_1] ; " + " ; ".join(altered)))
    text = (dossier.restored / "answer.md").read_text(encoding="utf-8")
    assert text == "4 377 219 ; " + " ; ".join(altered)
    assert f"unknown or altered: {', '.join(altered)}" in capsys.readouterr().out


def test_a_label_escaped_by_markdown_is_the_same_label(dossier, tmp_path, capsys):
    restore(answer(tmp_path, r"\[LOT\_1\], [LOT\_1], LOT\_1, [LOT\_9], [PRIX\_1 en lettres]"))
    text = (dossier.restored / "answer.md").read_text(encoding="utf-8")
    assert text == r"4 377 219, 4 377 219, 4 377 219, [LOT\_9], [PRIX\_1 en lettres]"
    assert r"unknown or altered: [LOT\_9], [PRIX\_1 en lettres]" in capsys.readouterr().out


def test_a_label_in_plain_words_is_reported_never_replaced():
    labels = Labels()
    labels.add("SOCIETE", "x inc.", "X INC.")
    labels.add("LOT", "4377219", "4 377 219")
    text = "Société 1 vend ; Personne 1 achète le lot 1."
    assert restorable(text, labels) == (0, ["Société 1"])  # no [PERSONNE_1], and "lot 1" is text


def test_brackets_that_hold_more_than_a_label_are_reported_in_full(dossier):
    labels = Labels(dossier.read_table().labels)
    assert restorable("[LOT_1, PRIX_1]", labels) == (0, ["[LOT_1, PRIX_1]"])
    # Written by a real model, asked for a price in words.
    assert restorable("[PRIX_1], soit [PRIX_1 en lettres]", labels) == (1, ["[PRIX_1 en lettres]"])
    assert restorable("[voir LOT_1 et LOT_9 ici]", labels) == (1, ["[voir LOT_1 et LOT_9 ici]"])


def test_plain_text_is_not_taken_for_a_label():
    text = "Le lot 12, date 1, note [1], article 1716, [voir annexe 2], snake_case_1, DOSSIER 3."
    assert restorable(text, Labels()) == (0, [])


def test_nothing_is_written_when_nothing_can_be_restored(dossier, tmp_path):
    for text, message in {
        "Aucune étiquette ici.": "holds no label",
        "Voir [PERSONNE_4].": r"only holds \[PERSONNE_4\]; check that dossier_01",
    }.items():
        with pytest.raises(SystemExit, match=message):
            restore(answer(tmp_path, text))
    with pytest.raises(SystemExit, match="no document was masked there"):
        restore(answer(tmp_path, "[LOT_1]"), "dossier_02")
    assert not dossier.restored.exists() and not (folder.ROOT / "dossier_02").exists()


def test_a_restored_answer_is_never_overwritten(dossier, tmp_path):
    restore(answer(tmp_path, "[LOT_1]"))
    with pytest.raises(SystemExit, match="already exists"):
        restore(answer(tmp_path, "[PRIX_1]"))
    assert (dossier.restored / "answer.md").read_text(encoding="utf-8") == "4 377 219"
