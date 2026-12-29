"""What the window shows and does, without opening it. Offline: the rules and a list of names."""

import re
import shutil
import unicodedata
from pathlib import Path
from typing import get_args

import pytest
from pydantic_ai.exceptions import ModelHTTPError, UnexpectedModelBehavior
from pydantic_ai.models.test import TestModel
from test_review import DEED, dossier, names  # noqa: F401 (dossier is a fixture)
from test_word import word  # noqa: F401 (fixture)

from deid_roundtrip import cli, documents, folder, locations, window
from deid_roundtrip.folder import Folder
from deid_roundtrip.masking import Category
from deid_roundtrip.window import PAGE, Bridge, read_page, suggest


@pytest.fixture
def bridge(dossier) -> Bridge:  # noqa: F811
    result = Bridge()
    result.open("document_1")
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
    view = bridge.open("document_1")
    assert (view["folder"], view["document"], view["waiting"]) == (
        "dossier_01",
        "document_1",
        ["document_1"],
    )
    assert sheet(view, "label") == (dossier.to_review / "document_1.txt").read_text("utf-8")
    assert sheet(view, "value") == DEED
    assert view["original"] == "Vente Rousseau.txt" and not view["corrected"]


def test_one_line_per_value_with_all_its_forms(bridge):
    values = {v["group"]: v for v in bridge.open("document_1")["values"]}
    price = values["PRIX_1"]
    assert (price["count"], price["can_be_shown"]) == (2, True)
    assert price["forms"] == ["CENT MILLE DOLLARS (100 000 $)", "100 000 $"]
    assert not values["PERSONNE_1"]["can_be_shown"]


def test_what_the_original_holds_besides_its_text(word, dossier):  # noqa: F811
    file = word(
        "<w:p><w:r><w:t>DOCUMENT FICTIF.</w:t><w:drawing><pic:pic/></w:drawing></w:r></w:p>"
    )
    dossier.mask_document(file, names)
    assert Bridge().open("document_2")["left_out"] == {"Images non copiées": 1}
    file.unlink()
    view = Bridge().open("document_2")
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


def test_unmask_a_name_masked_by_mistake(bridge):
    assert bridge.about("PERSONNE_1") == {"count": 1, "forms": ["Gilles ROUSSEAU"], "others": []}
    assert "refused" in bridge.reveal("PERSONNE_1")  # never without the confirmation
    view = bridge.reveal("PERSONNE_1", True)
    assert "Gilles ROUSSEAU" in sheet(view, "label")
    assert [v["is_name"] for v in view["readable"]] == [True]
    assert "[PERSONNE_1]" in sheet(bridge.undo(), "label")
    assert "refused" in bridge.about("PERSONNE_9")


def test_the_other_ways_to_write_a_name_stay_masked(originals):
    source = originals / "Lettre.txt"
    source.write_text("DOCUMENT FICTIF. Gilles ROUSSEAU écrit. Rousseau signe.", encoding="utf-8")
    bridge = Bridge("dossier_01")
    bridge.mask_file("dossier_01", str(source))
    bridge.open("document_1")
    bridge.mask("PERSONNE", "Rousseau")
    about = bridge.about("PERSONNE_1")
    assert (about["forms"], about["others"]) == (["Gilles ROUSSEAU"], ["Rousseau"])
    text = sheet(bridge.reveal("PERSONNE_1", True), "label")
    assert text == "DOCUMENT FICTIF. Gilles ROUSSEAU écrit. [PERSONNE_1b] signe."
    bridge.reveal("PERSONNE_1b", True)
    # Masked again together: one of them alone would leave "Gilles" readable.
    text = sheet(bridge.hide("PERSONNE_1b"), "label")
    assert text == "DOCUMENT FICTIF. [PERSONNE_1] écrit. [PERSONNE_1b] signe."


def test_a_refusal_is_a_french_sentence(bridge):
    assert "déjà masqués" in bridge.mask("PERSONNE", "Gilles ROUSSEAU")["refused"]
    assert "déjà masquée" in bridge.mask("PERSONNE", "[PERSONNE_1] vend")["refused"]
    assert "refused" in bridge.reveal("PERSONNE_1")  # a name is never shown
    assert "n'attend plus" in bridge.open("document_9")["refused"]


def test_leaving_a_copy_loses_its_corrections(bridge, dossier):  # noqa: F811
    table = dossier.read_table()
    bridge.mask("NUMERO", "Témoin")
    view = bridge.open("document_1")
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
    view = bridge.approve("dossier_01", "document_1")
    assert (view["approved_now"], view["document"]) == ("document_1", None)
    assert (view["waiting"], view["approved"]) == ([], ["document_1"])
    assert "Anne" not in (dossier.approved / "document_1.txt").read_text("utf-8")
    assert "refused" in bridge.approve("dossier_01", "document_1")


def test_only_the_copy_that_was_read_is_approved(bridge, dossier):  # noqa: F811
    for named in (("dossier_01", "document_2"), ("autre", "document_1")):
        assert "Une autre copie" in bridge.approve(*named)["refused"]
    assert not dossier.approved.exists()


def test_a_copy_that_changed_on_disk_is_not_approved(bridge, dossier):  # noqa: F811
    (dossier.to_review / "document_1.txt").write_text("something else", encoding="utf-8")
    assert "a changé sur le disque" in bridge.approve("dossier_01", "document_1")["refused"]
    assert not dossier.approved.exists()


# --- Documents ----------------------------------------------------------------------------


@pytest.fixture
def originals(tmp_path, monkeypatch):
    """A new folder with three originals, and a model that finds one name."""
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    output = {
        "renseignements": [
            {"categorie": "PERSONNE", "texte": "Gilles ROUSSEAU"},
            {"categorie": "PERSONNE", "texte": "Zoé ABSENTE"},
        ]
    }
    monkeypatch.setattr(window, "build_model", lambda _: TestModel(custom_output_args=output))
    source = tmp_path / "Originaux"
    (source / "Annexes").mkdir(parents=True)
    (source / "Vente.txt").write_text(DEED, encoding="utf-8")
    (source / "Annexes/Vide.txt").write_text(" ", encoding="utf-8")
    (source / "Budget.xlsx").touch()
    return source


def test_from_the_originals_to_an_approved_copy(originals):
    bridge = Bridge("dossier_01")
    view = bridge.choose("source", str(originals))
    pairs = {p["name"]: p for p in view["pairs"]}
    assert {n: p["state"] for n, p in pairs.items()} == {
        "Vente.txt": "none",
        "Vide.txt": "none",
        "Budget.xlsx": "unreadable",
    }
    assert pairs["Vide.txt"]["place"] == "Annexes" and pairs["Vente.txt"]["place"] == ""

    assert bridge.mask_file("dossier_01", pairs["Vente.txt"]["path"]) == {}
    assert "est vide" in bridge.mask_file("dossier_01", pairs["Vide.txt"]["path"])["refused"]
    pair = bridge.documents()["pairs"][0]
    assert (pair["state"], pair["document"], pair["approved"]) == ("review", "document_1", False)

    # What the model saw but that is not in the text must be looked for by the person.
    assert bridge.open("document_1")["lost"] == ["Zoé ABSENTE"]
    bridge.approve("dossier_01", "document_1")
    pair = next(p for p in bridge.documents()["pairs"] if p["name"] == "Vente.txt")
    assert (pair["state"], pair["approved"]) == ("match", True)


def test_a_copy_being_corrected_is_not_replaced(originals):
    bridge = Bridge("dossier_01")
    path = bridge.choose("source", str(originals))["pairs"][-2]["path"]
    bridge.mask_file("dossier_01", path)
    bridge.open("document_1")
    bridge.mask("NUMERO", "Témoin")
    assert "corrections" in bridge.mask_file("dossier_01", path, True)["refused"]
    bridge.undo()
    assert bridge.mask_file("dossier_01", path, True) == {}
    assert bridge.documents()["document"] is None  # the copy that was open is no longer that one


def test_a_model_that_is_not_there(originals, monkeypatch):
    def not_set(_):
        raise SystemExit('LLM_MODEL is not set: run with "uv run --env-file .env".')

    def fails(*_):
        raise UnexpectedModelBehavior("Gilles ROUSSEAU")

    bridge = Bridge("dossier_01")
    path = str(originals / "Vente.txt")
    monkeypatch.setattr(documents, "detect_with_llm", fails)
    refused = bridge.mask_file("dossier_01", path)["refused"]
    assert "inutilisable" in refused and "ROUSSEAU" not in refused
    bridge._agent = None
    monkeypatch.setattr(window, "build_model", not_set)
    assert "--env-file .env deid window" in bridge.mask_file("dossier_01", path)["refused"]
    assert not folder.ROOT.exists()


# --- The list: one line for one directory -------------------------------------------------


def listed_in(view: dict) -> dict[str, str]:
    return {line["name"]: line["id"] for line in view["folders"]}


def directories(root, *names: str) -> list[str]:
    for name in names:
        (root / name).mkdir(parents=True)
        (root / name / "Acte.txt").write_text("Rien à masquer.", "utf-8")
    return [str(root / name) for name in names]


def test_a_directory_joins_the_list_under_its_own_name(tmp_path):
    sale, will, other = directories(tmp_path, "Tremblay/Vente", "Testament d'été", "Roy/Vente")
    bridge = Bridge()
    assert (bridge.documents()["folders"], bridge.documents()["beside"]) == ([], "")
    view = bridge.choose("source", sale, True)
    assert (view["folder"], listed_in(view)) == ("Vente", {"Vente": "Vente"})
    assert [pair["name"] for pair in view["pairs"]] == ["Acte.txt"]
    assert Path(view["copies"]["shown"]).parts[-2:] == ("Vente", "approved")
    assert view["beside"] == str(tmp_path / "Tremblay")
    bridge.choose("source", will, True)
    view = bridge.choose("source", other, True)
    names = {
        "Roy/Vente": "Vente-2",
        "Testament d'été": "Testament-d-été",
        "Tremblay/Vente": "Vente",
    }
    assert listed_in(view) == names and list(listed_in(view)) == sorted(names)
    # Already in the list: it is opened, not added again.
    view = bridge.choose("source", sale, True)
    assert (view["folder"], listed_in(view)) == ("Vente", names)


def test_changing_the_directory_on_view(tmp_path):
    first, second, third = directories(tmp_path, "Un", "Deux", "Trois")
    bridge = Bridge()
    bridge.choose("source", first, True)
    # Nothing was masked: the new one takes its place.
    assert listed_in(bridge.choose("source", second)) == {"Deux": "Deux"}
    assert [path.name for path in folder.ROOT.iterdir() if path.is_dir()] == ["Deux"]
    # A copy was made: its folder stays, and the new one is added.
    Folder("Deux").mask_document(Path(second) / "Acte.txt", lambda text: [])
    view = bridge.choose("source", third)
    assert (view["folder"], listed_in(view)) == ("Trois", {"Deux": "Deux", "Trois": "Trois"})
    assert listed_in(bridge.choose("source", second)) == {"Deux": "Deux"}


def test_a_directory_that_moved_keeps_its_copies(tmp_path):
    before = Path(*directories(tmp_path, "Vente"))
    bridge = Bridge()
    bridge.choose("source", str(before), True)
    Folder("Vente").mask_document(before / "Acte.txt", lambda text: [])
    after = before.rename(tmp_path / "Vente 2026")
    assert bridge.documents()["source"]["exists"] is False
    view = bridge.choose("source", str(after))
    assert (view["folder"], listed_in(view)) == ("Vente", {"Vente 2026": "Vente"})
    assert [(pair["name"], pair["state"]) for pair in view["pairs"]] == [("Acte.txt", "review")]


def test_two_folders_of_the_commands_for_one_directory(tmp_path):
    acts = tmp_path / "Actes"
    acts.mkdir()
    for name, made in (("Un", "essai"), ("Deux", "dossier_01"), ("Trois", "dossier_01")):
        (acts / f"{name}.txt").write_text("Rien à masquer.", "utf-8")
        Folder(made).mask_document(acts / f"{name}.txt", lambda text: [])
    view = Bridge().documents()
    assert listed_in(view) == {"Actes": "dossier_01"}  # the one with the most copies
    assert {pair["name"] for pair in view["pairs"]} == {"Un.txt", "Deux.txt", "Trois.txt"}
    assert listed_in(Bridge("essai").documents()) == {"Actes": "essai"}  # asked by its name
    assert Folder("essai").read_table().documents and (folder.ROOT / "essai/to_review").is_dir()


def test_a_refused_directory_changes_nothing(originals, tmp_path):
    bridge = Bridge()
    assert "n'existe pas" in bridge.choose("source", str(tmp_path / "nulle-part"), True)["refused"]
    assert not folder.ROOT.exists()
    bridge.choose("source", str(originals), True)
    path = str(originals / "Vente.txt")
    bridge.mask_file("Originaux", path)
    bridge.open("document_1")
    bridge.mask("NUMERO", "Témoin")
    assert "refused" in bridge.choose("source", str(folder.ROOT), True)
    assert bridge.documents()["corrected"]  # the corrections are still there
    other = Path(*directories(tmp_path, "Autre"))
    assert bridge.choose("source", str(other), True)["document"] is None  # closed, taken back
    assert "NUMERO_1" not in Folder("Originaux").read_table().labels


def test_a_damaged_folder_does_not_hold_the_person_back(tmp_path):
    good, bad = directories(tmp_path, "Bon", "Mauvais")
    bridge = Bridge()
    bridge.choose("source", bad, True)
    bridge.choose("source", good, True)
    Folder("Mauvais").table_file.write_text('{"labels": ', "utf-8")

    view = bridge.documents("Mauvais")
    assert "abîmée" in view["problem"] and view["folder"] == "Mauvais"
    assert (view["pairs"], view["approved"]) == ([], [])
    view = bridge.documents("Bon")  # and back
    assert view["problem"] is None and [p["name"] for p in view["pairs"]] == ["Acte.txt"]
    assert bridge.browse("source")["verdict"]  # the chooser of another folder still opens

    Folder("Bon").table_file.unlink()  # only the damaged one is left when the window opens
    view = Bridge().documents()
    assert "abîmée" in view["problem"] and set(listed_in(view).values()) == {"Mauvais"}


def test_a_folder_copied_in_the_finder_does_not_stop_the_window(dossier):  # noqa: F811
    shutil.copytree(dossier.path, folder.ROOT / "dossier_01 copie")
    (folder.ROOT / "a.b").mkdir()
    (folder.ROOT / "a.b/table.json").write_text("{}", "utf-8")
    view = Bridge().documents()
    assert set(listed_in(view).values()) == {"dossier_01"} and view["problem"] is None


# --- Choosing a folder --------------------------------------------------------------------


def test_what_a_folder_stands_for(originals, tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(window, "open_path", lambda path: opened.append(str(path)))
    bridge = Bridge("dossier_09")
    assert bridge.documents()["origin"] is None
    source = tmp_path / "Vente Tremblay"
    source.mkdir()
    assert listed_in(bridge.choose("source", str(source))) == {"Vente Tremblay": "dossier_09"}
    assert bridge.show_originals() == {} and opened == [str(source)]
    source.rmdir()
    assert "introuvable" in bridge.show_originals()["refused"]
    (folder.ROOT / "dossier_09/table.json").write_text("damaged", "utf-8")
    assert listed_in(Bridge("dossier_10").documents()) == {"dossier_09": "dossier_09"}


def test_a_folder_made_with_the_commands_shows_its_whole_directory(tmp_path, monkeypatch):
    opened, made = [], Folder("dossier_09")
    monkeypatch.setattr(window, "open_path", lambda path: opened.append(str(path)))
    acts, others = tmp_path / "Actes", tmp_path / "Autres"
    for path in (acts / "Un.txt", acts / "Deux.txt", acts / "Sous/Trois.txt", others / "Six.txt"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Rien à masquer.", "utf-8")
    bridge = Bridge("dossier_09")
    assert bridge.documents()["origin"] is None  # nothing is masked yet

    def seen() -> tuple:
        view = bridge.documents()
        states = {pair["name"]: pair["state"] for pair in view["pairs"]}
        return *listed_in(view), view["holds"], states

    made.mask_document(acts / "Un.txt", lambda text: [])
    states = {"Un.txt": "review", "Deux.txt": "none", "Trois.txt": "none"}
    assert seen() == ("Actes", "", states)
    assert bridge.show_originals() == {} and opened == [str(acts)]
    assert made.read_table().source is None  # looking changes nothing
    made.mask_document(acts / "Sous/Trois.txt", lambda text: [])  # still the same directory
    assert seen() == ("Actes", "", states | {"Trois.txt": "review"})
    # Two directories: only what was masked, and its names.
    made.mask_document(others / "Six.txt", lambda text: [])
    states = dict.fromkeys(("Un.txt", "Trois.txt", "Six.txt"), "review")
    assert seen() == ("dossier_09", "Un.txt, Trois.txt et 1 de plus", states)
    assert "introuvable" in bridge.show_originals()["refused"]


def test_a_directory_that_cannot_be_chosen_is_not_listed(tmp_path, monkeypatch):
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    for name in ("scan.md", "autre.txt"):
        (tmp_path / name).write_text("Rien à masquer.", "utf-8")
    Folder("dossier_09").mask_document(tmp_path / "scan.md", lambda text: [])
    view = Bridge("dossier_09").documents()
    assert [pair["name"] for pair in view["pairs"]] == ["scan.md"]  # the tables are beside it
    assert (view["source"], view["holds"], view["origin"]) == (None, "scan.md", str(tmp_path))


def test_browse_tells_what_can_be_chosen(originals, tmp_path):
    bridge = Bridge("dossier_01")
    view = bridge.browse("source", str(originals))
    assert view["verdict"]["ok"] and "2 texte, 1 non lu" in view["verdict"]["text"]
    assert [(f["name"], f["count"]) for f in view["folders"]] == [("Annexes", 1)]
    bridge.choose("source", str(originals))
    assert bridge.browse("source")["recent"][0]["name"] == "Originaux"
    assert not bridge.browse("copies", str(originals))["verdict"]["ok"]
    (tmp_path / "projet/.git").mkdir(parents=True)
    line = next(f for f in bridge.browse("copies", str(tmp_path))["folders"] if f["watched"])
    assert (line["name"], line["watched"]) == ("projet", "Git")
    verdict = bridge.browse("copies", str(tmp_path / "projet"))["verdict"]
    assert not verdict["ok"] and "Git" in verdict["text"]
    assert "Git" in bridge.choose("copies", str(tmp_path / "projet"))["refused"]
    # A path that is gone leads to the nearest folder that still exists.
    assert bridge.browse("source", str(tmp_path / "gone/deeper"))["path"] == str(tmp_path)


def test_search_and_new_directory(originals, tmp_path, monkeypatch):
    bridge = Bridge("dossier_01")
    monkeypatch.setattr(locations, "search", lambda words: [originals])
    assert bridge.search("orig")["folders"][0]["name"] == "Originaux"
    assert bridge.search(str(tmp_path)) == {"folders": [], "path": str(tmp_path)}
    assert bridge.search("/nowhere/at/all")["path"] is None
    view = bridge.new_directory("copies", str(tmp_path), "Copies")
    assert view["path"] == str(tmp_path / "Copies") and "dossier_01" in view["verdict"]["text"]
    for name in ("", "../x", ".cache"):
        assert "refused" in bridge.new_directory("copies", str(tmp_path), name)


def test_accents_written_as_two_characters_in_a_question_or_a_copy(dossier):  # noqa: F811
    file = dossier.to_review / "document_1.txt"
    text = file.read_text("utf-8") + "\nMme Bélanger signe."
    file.write_text(unicodedata.normalize("NFD", text), encoding="utf-8")
    bridge = Bridge()
    bridge.open("document_1")
    assert bridge.mask("PERSONNE", "Bélanger")["changed"]
    question = unicodedata.normalize("NFD", "Que devait Mme Bélanger le 3 décembre 2026 ?")
    shown = bridge.question(question, [], [], [])["text"]
    assert "langer" not in shown and "2026" not in shown


def test_a_watched_place_of_the_tool_is_told_in_the_window(bridge, dossier, clipboard):  # noqa: F811
    (folder.ROOT / ".git").mkdir()
    before = dossier.table_file.read_bytes()
    for answer in (bridge.mask("NUMERO", "vend"), bridge.give("Bonjour", [], [], [], True)):
        assert "Refusé : ce que garde l'outil" in answer["refused"]
    assert dossier.table_file.read_bytes() == before and not clipboard


def test_every_refusal_of_the_engine_has_a_french_sentence():
    source = "".join(
        (PAGE.parent / f).read_text("utf-8")
        for f in ("folder.py", "documents.py", "review.py", "masking.py")
    )
    raised = re.findall(
        r'raise (?:FolderError|ReviewError|LabelConflict|IncompleteMasking)\(\s*f?"([^"]+)"', source
    )
    # Those that only a command can meet, or that the page prevents.
    elsewhere = ("nothing to restore", "this kind of file", "this label is not", "is not shown")
    elsewhere += (
        "nothing to undo",
        "has no table",
        "delete it, or rename",
        "always stays masked",
        "once confirmed",
    )
    left = [m for m in raised if not any(w in m for w in (*window.REFUSALS, *elsewhere))]
    assert len(raised) > 20 and left == ["{service} watches this place"]  # four of them, above


# --- Opening ------------------------------------------------------------------------------


@pytest.fixture
def clipboard(monkeypatch) -> list[str]:
    """Never the real one."""
    texts: list[str] = []
    monkeypatch.setattr(window, "to_clipboard", texts.append)
    return texts


def test_from_the_question_to_the_restored_answer(originals, clipboard):
    bridge = Bridge("dossier_01")
    bridge.choose("source", str(originals))
    text = "Que doit payer Gilles Rousseau, au 418 555-0142 ?"

    # Before the model has read it, only the rules and the folder: the name is still readable.
    before = bridge.question(text, [], [], [])
    assert not before["checked"] and "Rousseau" in before["text"]
    assert "pas encore relu" in bridge.give(text, [], [], [])["refused"] and not clipboard

    assert bridge.read_question(text) == {}
    after = bridge.question(text, [], [], [])
    assert after["checked"] and after["text"] == "Que doit payer [PERSONNE_1], au [TELEPHONE_1] ?"
    assert after["lost"] == ["Zoé ABSENTE"]
    assert not bridge._folder.read_table().labels  # nothing is kept until the message leaves

    assert "refused" not in bridge.give(text, [], [], [])
    assert clipboard[0].startswith(after["text"]) and "Rousseau" not in clipboard[0]

    answer = "[PERSONNE_1] doit [PRIX_9]."
    view = bridge.answer(answer)
    assert (view["count"], view["left"]) == (1, ["[PRIX_9]"])
    bridge.copy_answer(answer)
    assert clipboard[1] == "Gilles Rousseau doit [PRIX_9]."
    assert bridge.save_answer(answer) == {"name": "answer_1.md"}
    assert "Aucune étiquette" in bridge.save_answer("Rien.")["refused"]


def test_a_question_changed_after_the_reading_is_not_checked(originals, clipboard):
    bridge = Bridge("dossier_01")
    bridge.choose("source", str(originals))
    bridge.read_question("Bonjour.")
    assert "refused" in bridge.give("Bonjour Zoé.", [], [], [])
    assert "refused" not in bridge.give("Bonjour Zoé.", [], [], [], True)  # the person confirmed


def test_a_label_given_to_an_ai_survives_undo(bridge, dossier, clipboard):  # noqa: F811
    """Its number would otherwise go to someone else, and the answer would name that person."""
    bridge.mask("NUMERO", "Témoin")
    name = next(n for n, e in dossier.read_table().labels.items() if e.surface == "Témoin")
    bridge.give("Et le Témoin ?", [], [], [], True)
    assert name in clipboard[0]
    bridge.undo()
    assert name in dossier.read_table().labels


def test_nothing_to_review(tmp_path, monkeypatch):
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    view = Bridge().documents()
    assert (view["folder"], view["folders"], view["document"]) == ("dossier_01", [], None)
    assert (view["source"], view["pairs"]) == (None, [])
    assert not folder.ROOT.exists()  # looking creates nothing


def test_the_first_folder_is_one_with_a_copy_to_review(dossier, tmp_path):  # noqa: F811
    other = tmp_path / "Autres/Vente.txt"
    other.parent.mkdir()
    other.write_text((tmp_path / "Vente Rousseau.txt").read_text("utf-8"), "utf-8")
    Folder("autre").mask_document(other, names)
    assert Bridge()._folder.path.name == "autre"
    bridge = Bridge("autre")
    bridge.open("document_1")
    bridge.approve("autre", "document_1")
    assert Bridge()._folder.path.name == "dossier_01"


def test_the_command_opens_the_window(monkeypatch):
    opened = []
    monkeypatch.setattr(cli, "show_window", opened.append)
    cli.main(["window"])
    cli.main(["window", "--folder", "dossier_02"])
    assert opened == [None, "dossier_02"]


# --- The page -----------------------------------------------------------------------------


def test_the_page_can_neither_load_nor_send_anything():
    page = read_page()
    assert "default-src 'none'" in page and "const TYPES" in page and "--wine" in page
    assert not re.search(r"https?://|\bsrc=|@import|url\(|innerHTML|insertAdjacentHTML", page)


def test_the_page_names_every_category():
    named = re.search(r"const TYPES = \{(.+?)\}", read_page()).group(1)
    assert set(re.findall(r"(\w+): \"", named)) == set(get_args(Category))


def test_every_dialog_can_be_answered():
    """A button with a value closes its dialog, through a form or through the script."""
    page = read_page()
    dialogs = re.findall(r'<dialog id="([\w-]+)"(.*?)</dialog>', page, re.DOTALL)
    asking = {name for name, body in dialogs if 'value="yes"' in body and "<form" not in body}
    assert asking == {"leave", "unmask"}
    assert all(re.search(rf'\$\$\("[^"]*#{name} button', page) for name in asking)


def test_undo_leaves_the_dialogs_alone():
    """⌘Z in the search field of a dialog must not take back a correction behind it."""
    (line,) = re.findall(r'^.*e\.key === "z".*$', read_page(), re.MULTILINE)
    assert '!$("dialog[open]")' in line and '!e.target.matches("#words")' in line


def test_the_page_calls_only_what_exists():
    page = read_page()
    called = set(re.findall(r'(?:(?:call|change)\("|pywebview\.api\.)(\w+)', page))
    exposed = {name for name in vars(Bridge) if not name.startswith("_")}
    assert called == exposed


@pytest.mark.parametrize(
    ("pasted", "label"),
    [
        ("418\u00a0555-0199", "TELEPHONE"),  # as Word and many web pages write it
        ("418\u2011555\u20110199", "TELEPHONE"),
        ("G6P\u20110Z3", "CODE_POSTAL"),
        ("4\u2007377\u2007219", "LOT"),
        ("gilles\u200b.roy@exemple.ca", "COURRIEL"),
    ],
)
def test_unusual_characters_in_a_pasted_question(dossier, clipboard, pasted, label):  # noqa: F811
    bridge = Bridge("dossier_01")
    question = f"Le lot {pasted} ?" if label == "LOT" else f"Voir {pasted} ?"
    expected = f"{question.split()[0]}{' lot' * (label == 'LOT')} [{label}_1] ?"
    assert bridge.question(question, [], [], [])["text"] == expected
    bridge.give(question, [], [], [], True)
    assert f"[{label}_1] ?" in clipboard[0]


@pytest.mark.parametrize(
    ("status", "message", "expected"),
    [
        (507, "Model 'x' (34.44GB) does not fit", "Il n'y a pas assez de mémoire libre"),  # oMLX
        (500, "model requires more system memory (34 GiB) than is available (17 GiB)",
         "Il n'y a pas assez de mémoire libre"),  # Ollama
        (500, "internal error", "Le modèle local n'a pas répondu"),
    ],
)  # fmt: skip
def test_the_window_says_when_the_memory_is_full(dossier, monkeypatch, status, message, expected):  # noqa: F811
    def fails(*args):
        raise ModelHTTPError(status_code=status, model_name="x", body={"message": message})

    bridge = Bridge("dossier_01")
    monkeypatch.setattr(bridge, "_mask", fails)
    refused = bridge.mask_file("dossier_01", "acte.txt")["refused"]
    assert refused.startswith(expected) and "GB" not in refused
