"""Choosing the local model in the window. Offline."""

import hashlib
import json

import pytest
from conftest import private
from pydantic_ai.models.test import TestModel

from deid_roundtrip import folder, llm_detector, window
from deid_roundtrip.local_model import ServerError
from deid_roundtrip.models import MEASURES, by_merit, read_settings, settings_file, title
from deid_roundtrip.window import Bridge

QWEN, INKLING = "Qwen4-35B-A3B-oQ4e-mtp", "mlx-community--Inkling-2-Mini-oQ4e-mtp"


@pytest.fixture
def served(tmp_path, monkeypatch) -> list[str]:
    """The names that the server gives."""
    names = ["someone--New-7B", INKLING, QWEN]
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    monkeypatch.setattr(window, "list_models", lambda: list(names))
    monkeypatch.setenv("LLM_MODEL", QWEN)
    return names


def test_the_measured_models_come_first(served):
    view = Bridge().models()
    assert [m["title"] for m in view["models"]] == ["Qwen4 35B", "Inkling 2 Mini", "New-7B"]
    assert [m["chosen"] for m in view["models"]] == [True, False, False]
    assert view["models"][0]["measure"]["found"] == 155 and not view["models"][2]["measure"]
    assert (view["current"], view["problem"]) == ("Qwen4 35B", "")


def test_the_choice_is_kept_and_used(served, tmp_path, monkeypatch):
    built = []

    def build(name):
        built.append(name)
        return TestModel(custom_output_args={"renseignements": []})

    monkeypatch.setattr(window, "build_model", build)
    source = tmp_path / "Note.txt"
    source.write_text("DOCUMENT FICTIF.", encoding="utf-8")
    bridge = Bridge("dossier_01")
    assert bridge.mask_file("dossier_01", str(source)) == {}
    bridge.read_question("Bonjour.")
    assert bridge.question("Bonjour.", [], [], [])["checked"]

    assert bridge.choose_model(INKLING)["current"] == "Inkling 2 Mini"
    assert not bridge.question("Bonjour.", [], [], [])["checked"]  # the new one has not read it
    assert bridge.mask_file("dossier_01", str(source), True) == {}
    assert built == [QWEN, INKLING]
    assert Bridge().models()["current"] == "Inkling 2 Mini"  # at the next opening too
    assert private(settings_file())


def test_only_a_model_of_the_server_can_be_chosen(served):
    assert "plus sur le serveur" in Bridge().choose_model("gpt-6")["refused"]
    assert not settings_file().exists()


def test_a_chosen_model_that_left_the_server(served):
    Bridge().choose_model(INKLING)
    served.remove(INKLING)
    view = Bridge().models()
    assert view["current"] == "Inkling 2 Mini" and "plus sur le serveur" in view["problem"]
    assert not any(m["chosen"] for m in view["models"])  # never replaced without a word


def test_a_server_that_is_off(served, monkeypatch):
    def off():
        raise ServerError("the local server does not answer")

    monkeypatch.setattr(window, "list_models", off)
    view = Bridge().models()
    assert view["models"] == [] and "Ouvrez oMLX ou Ollama" in view["problem"]
    assert view["problem"] == Bridge().choose_model(QWEN)["refused"]


def test_a_damaged_choice_is_ignored(served):
    settings_file().parent.mkdir()
    settings_file().write_text("{", encoding="utf-8")
    assert read_settings().model is None and Bridge().models()["current"] == "Qwen4 35B"


def test_names_without_the_publisher():
    assert title("mlx-community--Any-Model-4bit") == "Any-Model-4bit" and title("plain") == "plain"
    assert by_merit(["z", *reversed(MEASURES)]) == [*MEASURES, "z"]
    assert all(m.found <= m.expected and m.names_found <= m.names_expected
               for m in MEASURES.values())  # fmt: skip


def test_the_measures_were_made_with_this_prompt():
    """If this fails, measure every model again, then change MEASURES and this fingerprint."""
    schema = json.dumps(llm_detector.Renseignements.model_json_schema(), sort_keys=True)
    text = llm_detector.INSTRUCTIONS + schema
    assert hashlib.sha256(text.encode()).hexdigest()[:16] == "aa528db874273ad4"
