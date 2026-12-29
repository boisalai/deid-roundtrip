"""Plain text, before the rules read it: characters and Markdown signs that hide a value."""

import unicodedata

import pytest

from deid_roundtrip.folder import read_document
from deid_roundtrip.masking import detect
from deid_roundtrip.words import plain_characters, plain_markdown


@pytest.mark.parametrize(
    ("markdown", "category", "value"),
    [
        ("le lot **4 377 219** du cadastre", "LOT", "4 377 219"),
        ("le lot n<sup>o</sup> **4 377 219**", "LOT", "4 377 219"),
        ("publié sous le numéro **21 507 336**", "INSCRIPTION", "21 507 336"),
        ("le 1<sup>er</sup> mars 2026", "DATE", "1er mars 2026"),
        ("pour **345 000,00 \\$**", "PRIX", "345 000,00 $"),
        ("Lévis G6V&nbsp;0Z1", "CODE_POSTAL", "G6V 0Z1"),
        (r"*notaire@exemple\.ca*", "COURRIEL", "notaire@exemple.ca"),
    ],
)
def test_markdown_does_not_hide_a_value(markdown, category, value):
    text = plain_characters(plain_markdown(markdown))
    assert [(e.category, text[e.start : e.end]) for e in detect(text)] == [(category, value)]


def test_raised_letters_in_unicode():
    text = plain_characters("Mᵉ ROY, le 1ᵉʳ mars 2026")
    assert text == "Me ROY, le 1er mars 2026"
    assert [text[e.start : e.end] for e in detect(text)] == ["1er mars 2026"]


@pytest.mark.parametrize(
    ("typed", "plain"),
    [
        ("La\ufb01tte, Du\ufb04ey, Jo\ufb00re", "Lafitte, Duffley, Joffre"),
        ("D\u02bcAmours, D\u2018Amours, D`Amours", "D’Amours, D’Amours, D’Amours"),
        ("Jean\u2013Pierre Roy\u2013\nCôté", "Jean-Pierre Roy-\nCôté"),
        ("418\u2013555\u20130199", "418-555-0199"),
        ("418 \u2013 555 \u2013 0199", "418 - 555 - 0199"),
        # A dash, or quotation marks: they stay.
        ("Le prix \u2013 élevé \u2013 baisse.", "Le prix \u2013 élevé \u2013 baisse."),
        ("Oui\u2014non.", "Oui\u2014non."),
        ("Il dit \u2018oui\u2019 et `non`.", "Il dit \u2018oui\u2019 et `non`."),
    ],
)  # fmt: skip
def test_unusual_characters_become_plain(typed, plain):
    assert plain_characters(typed) == plain


def test_what_gives_structure_stays():
    text = "# Titre\n\n* un\n* deux\n\n***\n\n| a | b |\n| --- | --- |\n\n5 * 3 = 15, a == b\n"
    assert plain_markdown(text) == text
    assert plain_markdown("22 m<sup>2</sup>, ***très*** *important*") == "22 m^2, très important"


def test_a_page_mark_does_not_cut_the_text():
    pages = "<!-- page PDF 1 · folio 1 -->\n\n{}\n\n<!-- page PDF 2 -->\n\n{}\n"
    text = plain_markdown(pages.format("publié sous le numéro", "28 117 406."))
    assert text == "publié sous le numéro\n28 117 406.\n"
    assert [e.category for e in detect(text)] == ["INSCRIPTION"]
    assert plain_markdown(pages.format("Fin.", "Suite")) == "Fin.\n\nSuite\n"
    assert plain_markdown(pages.format("Fin", "# Titre")) == "Fin\n\n# Titre\n"


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("dossier 155-14-000 231-265", "DOSSIER"),
        ("dossier 155-14-\n000231-265", "DOSSIER"),
        ("Tél. 418 555-\n0142", "TELEPHONE"),
        ("Tél. 418\n555-0142", "TELEPHONE"),
        ("Lévis G6V\n0Z1", "CODE_POSTAL"),
        ("le lot 4 377\n219", "LOT"),
        ("NAS : 046 454\n286", "NAS"),
        ("NAS : 046\n454 286", "NAS"),
        ("NAS :\n046-454-286", "NAS"),
        ("TPS 123 456 789\nRT 0001", "TAXE"),
        ("née le 3 mars\n1984", "DATE_NAISSANCE"),  # masked whole, whatever the category
        ("pour 345 000,00\n$", "PRIX"),
        ("le 14 mars\n2026", "DATE"),
    ],
)
def test_a_number_cut_at_the_end_of_a_line(text, category):
    assert [(e.category, text[e.end :]) for e in detect(text)] == [(category, "")]


def test_a_page_number_or_a_blank_line_between():
    text = "publié sous le numéro\n3\n28 117 406"
    assert "28 117 406" in [text[e.start : e.end].strip() for e in detect(text)]
    assert detect("en 418\n\n555-0142") == []  # two paragraphs


def test_only_markdown_files_lose_these_signs(tmp_path):
    for name, expected in {"a.md": "le lot 4 377 219", "a.txt": "le lot **4 377 219**"}.items():
        (tmp_path / name).write_text("le lot **4 377 219**", encoding="utf-8")
        assert read_document(tmp_path / name) == (expected, {})


def test_accents_written_as_two_characters(tmp_path):
    """macOS and some programs write "é" as "e" and an accent: the rules did not know it."""
    text = "Mme Côté, née le 14 février 1980, vend le 3 décembre 2026 à Lévis."
    file = tmp_path / "Lettre.txt"
    file.write_text(unicodedata.normalize("NFD", text), encoding="utf-8")
    read, _ = read_document(file)
    assert read == text
    assert [e.category for e in detect(read)] == ["DATE_NAISSANCE", "DATE"]
