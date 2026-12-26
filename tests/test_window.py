"""What the window shows and does, without opening it. Offline: the rules and a list of names."""

import re
from typing import get_args

import pytest
from test_review import DEED, dossier, names  # noqa: F401 (dossier is a fixture)
from test_word import word  # noqa: F401 (fixture)

from deid_roundtrip import cli, folder, window
from deid_roundtrip.folder import Folder
from deid_roundtrip.masking import Category
from deid_roundtrip.window import PAGE, Bridge, suggest


@pytest.fixture
def bridge(dossier) -> Bridge:  # noqa: F811
    result = Bridge()
    result.start()
    return result


def sheet(view: dict, key: str) -> str:
    """One of the two sheets: "label" for the copy, "value" for the real values."""

    def shown(piece):
        if isinstance(piece, str):
            return piece
        return f"[{piece['label']}]" if key == "label" else piece["value"]

    return "\n".join("".join(map(shown, line)) for line in view["lines"])


# --- What is shown ------------------------------------------------------------------------


def test_the_two_sheets_hold_the_copy_and_the_real_values(bridge, dossier):  # noqa: F811
    view = bridge.start()
    assert (view["folder"], view["document"], view["waiting"]) == (
        "dossier_01",
        "document_1",
        ["document_1"],
    )
    assert sheet(view, "label") == (dossier.to_review / "document_1.txt").read_text("utf-8")
    assert sheet(view, "value") == DEED
    assert view["original"] == "Vente Rousseau.txt" and not view["corrected"]


def test_one_line_per_value_with_all_its_forms(bridge):
    values = {v["group"]: v for v in bridge.start()["values"]}
    price = values["PRIX_1"]
    assert (price["count"], price["can_be_shown"]) == (2, True)
    assert price["forms"] == ["CENT MILLE DOLLARS (100 000 $)", "100 000 $"]
    assert not values["PERSONNE_1"]["can_be_shown"]


def test_what_the_original_holds_besides_its_text(word, dossier):  # noqa: F811
    file = word(
        "<w:p><w:r><w:t>DOCUMENT FICTIF.</w:t><w:drawing><pic:pic/></w:drawing></w:r></w:p>"
    )
    dossier.mask_document(file, names)
    assert Bridge().open("dossier_01", "document_2")["left_out"] == {"Images non copiées": 1}
    file.unlink()
    view = Bridge().open("dossier_01", "document_2")
    assert (view["original"], view["left_out"]) == (None, {})


def test_every_kind_left_out_has_a_french_name():
    source = "".join((PAGE.parent / f).read_text("utf-8") for f in ("word.py", "pdf.py"))
    kinds = set(re.findall(r'counts\["([^"]+)"\]', source))
    kinds |= set(re.findall(r'^    "\w+": "([a-z ]+)",$', source, re.MULTILINE))
    assert len(kinds) >= 8 and kinds <= set(window.LEFT_OUT)


# --- Corrections --------------------------------------------------------------------------


def test_correct_then_take_back(bridge, dossier):  # noqa: F811
    table = dossier.read_table()
    assert bridge.look("anne dubois") == {"count": 2, "category": "NUMERO"}
    view = bridge.mask("PERSONNE", "Anne DU-\nBOIS")  # selected over two lines
    assert view["changed"] == ["PERSONNE_2", "PERSONNE_2"] and view["corrected"]
    assert "Anne" not in sheet(view, "label") and "Anne" in sheet(view, "value")
    view = bridge.reveal("LIEU_1")
    assert "Lévis" in sheet(view, "label") and view["readable"][0]["label"] == "LIEU_1"
    assert "Lévis" not in sheet(bridge.hide("LIEU_1"), "label")
    for _ in range(3):
        view = bridge.undo()
    assert not view["corrected"] and dossier.read_table() == table


def test_a_refusal_is_a_french_sentence(bridge):
    assert "déjà masqués" in bridge.mask("PERSONNE", "Gilles ROUSSEAU")["refused"]
    assert "déjà masquée" in bridge.mask("PERSONNE", "[PERSONNE_1] vend")["refused"]
    assert "refused" in bridge.reveal("PERSONNE_1")  # a name is never shown
    assert "n'attend plus" in bridge.open("dossier_01", "document_9")["refused"]


def test_leaving_a_copy_loses_its_corrections(bridge, dossier):  # noqa: F811
    table = dossier.read_table()
    bridge.mask("NUMERO", "Témoin")
    view = bridge.open("dossier_01", "document_1")
    assert "Témoin" in sheet(view, "label") and dossier.read_table() == table


def test_closing_asks_first_only_with_corrections(bridge):
    class Window:
        confirm_close = False

    bridge._window = Window()
    bridge.mask("NUMERO", "Témoin")
    assert bridge._window.confirm_close
    bridge.undo()
    assert not bridge._window.confirm_close


@pytest.mark.parametrize(
    ("passage", "category"),
    [
        ("Anne DUBOIS", "PERSONNE"),
        ("77, rue des Pins-Gris", "ADRESSE"),
        ("ancien maire", "NUMERO"),
        ("300 000 $", "PRIX"),
        ("14 mars 2026", "DATE"),
        ("anne@exemple.ca", "COURRIEL"),
        ("", "NUMERO"),
    ],
)
def test_the_type_offered_first(passage, category):
    assert suggest(passage) == category


# --- Approval -----------------------------------------------------------------------------


def test_approve(bridge, dossier):  # noqa: F811
    bridge.mask("PERSONNE", "Anne DUBOIS")
    view = bridge.approve()
    assert (view["approved_now"], view["document"]) == ("document_1", None)
    assert (view["waiting"], view["approved"]) == ([], ["document_1"])
    assert "Anne" not in (dossier.approved / "document_1.txt").read_text("utf-8")
    assert "refused" in bridge.approve()


def test_a_copy_that_changed_on_disk_is_not_approved(bridge, dossier):  # noqa: F811
    (dossier.to_review / "document_1.txt").write_text("something else", encoding="utf-8")
    assert "a changé sur le disque" in bridge.approve()["refused"]
    assert not dossier.approved.exists()


# --- Opening ------------------------------------------------------------------------------


def test_nothing_to_review(tmp_path, monkeypatch):
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    view = Bridge().start()
    assert (view["folder"], view["folders"], view["document"]) == ("dossier_01", [], None)
    assert not folder.ROOT.exists()  # looking creates nothing


def test_the_first_folder_is_one_with_a_copy_to_review(dossier, tmp_path):  # noqa: F811
    Folder("autre").mask_document(tmp_path / "Vente Rousseau.txt", names)
    assert Bridge()._folder.path.name == "autre"
    bridge = Bridge("autre")
    bridge.start()
    bridge.approve()
    assert Bridge()._folder.path.name == "dossier_01"


def test_the_command_opens_the_window(monkeypatch):
    opened = []
    monkeypatch.setattr(cli, "show_window", opened.append)
    cli.main(["window"])
    cli.main(["window", "--folder", "dossier_02"])
    assert opened == [None, "dossier_02"]


# --- The page -----------------------------------------------------------------------------


def test_the_page_can_neither_load_nor_send_anything():
    page = PAGE.read_text("utf-8")
    assert "default-src 'none'" in page
    assert not re.search(r"https?://|\bsrc=|@import|url\(|innerHTML|insertAdjacentHTML", page)


def test_the_page_names_every_category():
    named = re.search(r"const TYPES = \{(.+?)\}", PAGE.read_text("utf-8")).group(1)
    assert set(re.findall(r"(\w+): \"", named)) == set(get_args(Category))


def test_the_page_calls_only_what_exists():
    page = PAGE.read_text("utf-8")
    called = set(re.findall(r'(?:call|change)\("(\w+)"', page))
    exposed = {name for name in vars(Bridge) if not name.startswith("_")}
    assert called == exposed
