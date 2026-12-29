"""The two languages of the window. A sentence without its English would stay in French."""

import ast
import re
from html.parser import HTMLParser

import pytest

from deid_roundtrip import __version__, app, cli, window
from deid_roundtrip.exchange import INSTRUCTION
from deid_roundtrip.language import ENGLISH, say
from deid_roundtrip.models import MEASURES, read_settings
from deid_roundtrip.window import PAGE, Bridge, read_page

SCRIPT = (PAGE / "script.js").read_text("utf-8")
SAME = {
    "⌘Z",
    "Ctrl+Z",
    "Dépersonnaliser",
    "Français",
    "English",
    "(instruction)",
    "Version (version)",
}  # and in both languages


class Words(HTMLParser):
    """Every sentence of index.html: the texts, and what a screen reader says."""

    def __init__(self) -> None:
        super().__init__()
        self.found: set[str] = set()
        self.quiet = False

    def handle_starttag(self, tag, attributes):
        self.quiet = tag in ("script", "style")
        said = ("placeholder", "aria-label", "title")
        self.found |= {value for name, value in attributes if name in said}

    def handle_data(self, data):
        if data.strip() and not self.quiet:
            self.found.add(data.strip())


def in_the_page() -> set[str]:
    words = Words()
    words.feed((PAGE / "index.html").read_text("utf-8"))
    return words.found - SAME


def in_the_script() -> set[str]:
    """Whatever `say` and `plural` receive, directly or through a table or a condition."""
    literals = re.findall(r'"((?:[^"\\\n]|\\.)*)"', SCRIPT)
    return {text for text in literals if text in ENGLISH}


def said_by_the_script() -> set[str]:
    """The literals in the first argument of each `say(…)`, short words included."""
    found = set()
    for call in re.finditer(r"(?<![\w.])say\(", SCRIPT):
        depth, end = 0, call.end()
        parts = re.finditer(r'"(?:[^"\\\n]|\\.)*"|[()\[\]{},]', SCRIPT[end:])
        for part in parts:
            text = part[0]
            if text[0] == '"':
                before = SCRIPT[end : end + part.start()].rstrip()
                if not before.endswith(("==", "[")):  # compared, or a key: not said
                    found.add(text[1:-1])
            elif depth == 0 and text in ",)":
                break
            else:
                depth += {"(": 1, "[": 1, "{": 1, ",": 0}.get(text, -1)
    return found


def in_python() -> set[str]:
    """What looks like a sentence in French, wherever it stands, and what the tables hold."""
    found = set()
    for file in ("window.py", "app.py"):
        tree = ast.parse((PAGE.parent / file).read_text("utf-8"))
        explained = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}  # docstrings
        texts = (
            n for n in ast.walk(tree) if isinstance(n, ast.Constant) and id(n) not in explained
        )
        found |= {n.value for n in texts if isinstance(n.value, str)}
    looks = {t for t in found if t in ENGLISH or re.search(r"[à-ÿ«]|^[A-Z][a-z']+ [a-z]", t)}
    tables = (window.REFUSALS, window.MODEL_TROUBLES, window.LEFT_OUT, window.KINDS, window.PLACES)
    listed = {text for table in tables for text in table.values()}
    notes = {measure.note for measure in MEASURES.values()}
    elsewhere = {
        *SAME,
        *window.FRENCH_MENU.values(),
        *window.REFUSALS,
        app.LAUNCHER,
        app.ENTRY,
        "[^\\W\\d]",
    }
    return (looks | listed | notes | {INSTRUCTION}) - elsewhere


def test_every_sentence_has_its_english():
    names = {"Word", "PDF"}
    missing = (in_the_page() | in_python()) - names - set(ENGLISH)
    assert not missing
    # In the script, what looks like a sentence: a capital or an accent, and no code around it.
    literals = set(re.findall(r'"((?:[^"\\\n]|\\.)*)"', SCRIPT))
    looks = {t for t in literals if re.search(r"^[A-ZÀ-Ý][a-zà-ÿ']+(?![\w-])|[à-ÿ]|\w \w+ \w", t)}
    code = {"Enter", "Escape", "Copies", "english.json", "search the web", *SAME}
    assert {t for t in looks - code - set(ENGLISH) if not re.search(r"[#$\[=]", t)} == set()


def test_every_word_that_is_said_has_its_english():
    assert len(said_by_the_script()) > 60
    assert said_by_the_script() - set(ENGLISH) - SAME - {"match"} == set()  # a state, compared
    tables = re.findall(r"^const (?:TYPES|OFFERED|STATES) = \{(.*)\};", SCRIPT, re.M)
    words = {word for table in tables for word in re.findall(r': "([^"]+)"', table)}
    assert len(tables) >= 2 and words - set(ENGLISH) - SAME == set()


def test_what_python_says_changes_too():
    bridge = Bridge("dossier_01")

    def said() -> list[str]:
        notes = [window.measured(name)["note"] for name in MEASURES]
        return [bridge.open_original()["refused"], *window.leaving().values(), *notes]

    french = said()
    bridge.choose_language("en")
    assert said() == [ENGLISH[sentence] for sentence in french] != french


def test_no_english_without_its_french():
    assert set(ENGLISH) - in_the_page() - in_the_script() - in_python() == set()


def test_the_french_says_vous():
    tutorial = (PAGE.parents[2] / "docs/tutorial.fr.md").read_text("utf-8")
    familiar = re.compile(r"\b(?:tu|te|ton|ta|tes|toi)\b|\bt'", re.I)
    assert [s for s in [*ENGLISH, app.LAUNCHER, *tutorial.splitlines()] if familiar.search(s)] == []


def test_both_languages_hold_the_same_values():
    values = {french: re.findall(r"\{\w+\}", french) for french in ENGLISH}
    assert all(sorted(re.findall(r"\{\w+\}", ENGLISH[f])) == sorted(v) for f, v in values.items())


def test_the_choice_is_kept_and_leaves_the_model_alone(monkeypatch):
    model = "Qwen4-35B-A3B-oQ4e-mtp"
    monkeypatch.setattr(window, "list_models", lambda: [model])
    bridge = Bridge("dossier_01")
    assert say("Aucun") == "Aucun" and '<html lang="fr">' in read_page()
    bridge.choose_model(model)
    assert bridge.choose_language("en") == {}
    assert (read_settings().language, read_settings().model) == ("en", model)
    assert '<html lang="en">' in read_page() and bridge.models()["models"][0]["measure"]["note"]
    assert "no longer on the server" in bridge.choose_model("gpt-6")["refused"]
    bridge.choose_model(model)
    assert read_settings().language == "en"
    bridge.choose_language("fr")
    assert "plus sur le serveur" in bridge.choose_model("gpt-6")["refused"]


def test_a_value_is_never_read_as_a_sentence():
    """A folder or a file can have braces in its name."""
    assert say("Dans {place}", place="{name} {0}") == "Dans {name} {0}"


def test_the_page_holds_the_english():
    page = read_page()
    assert '"english.json"' not in page and "To review" in page
    assert page.count("</script>") == 1  # no sentence closes the script


def test_the_version_is_the_same_everywhere(capsys):
    root = PAGE.parents[2]
    assert f'version = "{__version__}"' in (root / "pyproject.toml").read_text("utf-8")
    assert re.search(r"^## (\S+),", (root / "CHANGELOG.md").read_text("utf-8"), re.M).group(1) == (
        __version__
    )
    assert f"This is version {__version__}." in (root / "README.md").read_text("utf-8")
    assert read_page().count(f"Version {__version__}") == 2
    with pytest.raises(SystemExit):
        cli.main(["--version"])
    assert capsys.readouterr().out == f"deid {__version__}\n"


@pytest.mark.parametrize(
    ("name", "drawn"),
    [("Qwen4-35B-A3B-oQ4e-mtp", "qwen"), ("mlx-community--Ministral-3-14B", "mistral")],
)
def test_the_logo_of_a_model_is_in_the_page(name, drawn):
    rules = dict(re.findall(r'/(\w+)/i\.test\(name\) \? "(\w+)"', SCRIPT))
    assert next(logo for word, logo in rules.items() if word in name.lower()) == drawn
    assert {*rules.values(), "other"} == set(re.findall(r'data-logo="(\w+)"', read_page()))


def test_every_screen_has_its_help():
    screens = set(re.findall(r'<main id="(\w+)"', read_page()))
    assert len(screens) == 5 and screens <= set(re.findall(r'data-help="(\w+)"', read_page()))
