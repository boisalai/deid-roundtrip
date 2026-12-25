"""Rules, labels, verification, restoration. Offline."""

import re
from pathlib import Path

import pytest

from deid_roundtrip.evaluation import load_deeds
from deid_roundtrip.masking import (
    LABEL,
    Entity,
    IncompleteMasking,
    detect,
    key_from_env,
    make_label,
    mask,
    restore,
    verify,
)

DATA = Path(__file__).parent.parent / "data"
KEY = b"cle-de-test-seulement-0123456789"


def categories(text: str) -> list[str]:
    return [e.category for e in detect(text)]


def present(text: str, digits: str) -> bool:
    """Is the value still there, grouped or not ("4 377 219", "4377219")?"""
    body = "[ \u00a0\u202f\n-]?".join(digits)
    return re.search(rf"(?<!\d)(?<!\d )(?:{body})(?! ?\d)(?![,.]\d)", text) is not None


# --- Fixed forms --------------------------------------------------------------------------


def test_email_phone_postal_code():
    text = "Joindre Me Lemire à notaire@exemple.ca ou au (819) 555-0142, Victoriaville G6P 0Z3."
    assert categories(text) == ["COURRIEL", "TELEPHONE", "CODE_POSTAL"]


def test_sin_requires_the_luhn_check():
    # 046 454 286: sample number, valid by the Luhn check; 046 454 287 is not.
    assert categories("NAS : 046 454 286.") == ["NAS"]
    assert categories("NAS : 046 454 287.") == []


def test_sin_in_one_block_requires_a_context():
    assert categories("numéro d'assurance sociale 046454286") == ["NAS"]
    assert categories("référence 046454286") == []


def test_date_of_birth_after_ne_le():
    texts = {
        "Léa GAUTHIER, mineure, née le trois juin deux mille onze, domiciliée": "trois juin deux "
        "mille onze",
        "Kevin NGUYEN, né le 3 mars 1984 à Québec ;": "3 mars 1984",
        "The buyer, born on June 1, 1990, resides": "June 1, 1990",
    }
    for text, date in texts.items():
        entities = detect(text)
        assert [(e.category, text[e.start : e.end]) for e in entities] == [("DATE_NAISSANCE", date)]
    for text in ("Il ne le sait pas, dit-il.", "Avis donné le 3 mars 2026.", "né le notaire"):
        assert categories(text) == []


def test_sales_taxes_and_court_file():
    text = (
        "inscrite aux fichiers de la TPS et de la TVQ sous les numéros 123456789 RT0001 et "
        "1234567890 TQ0001. Dossier de la Cour supérieure no 155-14-000231-265."
    )
    assert categories(text) == ["TAXE", "TAXE", "DOSSIER"]


# --- Numbers that only their context tells apart ------------------------------------------


def test_spelled_out_lot_masked_with_its_digits():
    text = (
        "comme étant le lot numéro QUATRE MILLIONS TROIS CENT SOIXANTE-DIX-SEPT MILLE DEUX CENT "
        "DIX-NEUF (4 377 219) du cadastre du Québec."
    )
    result = mask(text, KEY)
    assert result.text == (
        f"comme étant le lot numéro {make_label('LOT', '4377219', KEY)} du cadastre du Québec."
    )


def test_lot_in_english():
    text = (
        "known as lot number TWO MILLION ONE HUNDRED SIXTY THOUSAND EIGHT HUNDRED AND FIVE "
        "(2 160 805) of the Cadastre of Québec"
    )
    result = mask(text, KEY)
    assert "TWO" not in result.text and not present(result.text, "2160805")


def test_list_of_lots():
    text = "les lots 4 377 219, 4 377 220 et 4 377 221 du cadastre du Québec"
    assert [e.value for e in detect(text)] == ["4377219", "4377220", "4377221"]


def test_old_cadastre():
    text = "une partie du lot DEUX CENT QUARANTE-CINQ (245) et le lot 412-8 du cadastre"
    assert [(e.category, e.value) for e in detect(text)] == [("LOT", "245"), ("LOT", "4128")]


def test_registration_minute_and_neq_are_told_apart():
    text = (
        "une hypothèque publiée sous le numéro 21 507 336 ; un certificat préparé le douze juin, "
        "sous le numéro 8 431 de ses minutes ; une société immatriculée au registre des "
        "entreprises sous le numéro 1178452291, ici représentée. DONT ACTE sous le numéro "
        "DEUX MILLE QUATRE CENT TRENTE-SEPT (2 437) des minutes de la notaire soussignée."
    )
    assert categories(text) == ["INSCRIPTION", "MINUTE", "NEQ", "MINUTE"]


def test_registration_in_a_list_or_an_index():
    text = "Inscriptions radiées :\n\n- 18 402 664 — Hypothèque\n3 118 502      Servitude (radiée)"
    assert categories(text) == ["INSCRIPTION", "INSCRIPTION"]


def test_amounts_measures_and_civic_numbers_stay():
    text = (
        "Le lot 4 377 219, d'une superficie de 22 400 m², portant le numéro 77, rue des "
        "Pins-Gris, est vendu pour 335 000,00 $ ; solde de l'hypothèque : 88 412,57 $."
    )
    result = mask(text, KEY)
    for untouched in ("22 400 m²", "le numéro 77, rue", "335 000,00 $", "88 412,57 $"):
        assert untouched in result.text
    assert [e.category for e in result.entities] == ["LOT"]


def test_ocr_line_breaks():
    text = (
        "le lot nu-\nméro CINQ MILLIONS HUIT CENT SOIXANTE-DIX MILLE QUA-\nTRE CENT DOUZE "
        "(5 870 412) du cadastre ; DONT ACTE sous le numéro SEPT MIL-\nLE DEUX CENT QUATRE "
        "(7 204) des minutes ; certificat sous le numéro 21 908 de ses minu-\ntes."
    )
    result = mask(text, KEY)
    assert [e.category for e in result.entities] == ["LOT", "MINUTE", "MINUTE"]
    for word in ("CINQ", "QUA-", "SEPT", "MIL-", "21 908"):
        assert word not in result.text


# --- Labels, consistency, verification, restoration ---------------------------------------


def test_labels_are_stable_and_specific_to_the_key():
    first = mask("lot 4 377 219", KEY).text
    assert re.fullmatch(r"lot \[LOT_[0-9a-f]{6}\]", first)
    # Another document, another spelling of the same value: same label.
    assert mask("le lot 4377219 du cadastre", KEY).text == f"le {first} du cadastre"
    assert first != mask("lot 4 377 219", b"une-autre-cle-de-test-987654").text


def test_every_spelling_of_a_value_is_masked():
    text = "Le lot 4 377 219 est vendu. Voir le plan 4377219 annexé."
    result = mask(text, KEY)
    name = make_label("LOT", "4377219", KEY)
    assert result.text == f"Le lot {name} est vendu. Voir le plan {name} annexé."


def test_verification_blocks_a_remaining_value():
    entity = Entity(4, 13, "LOT", "4377219")
    with pytest.raises(IncompleteMasking):
        verify("lot [LOT_000000] ; rappel : 4377219", [entity])


def test_verification_blocks_a_remaining_spelled_out_number():
    with pytest.raises(IncompleteMasking, match="spelled-out"):
        verify("le lot numéro QUATRE MILLIONS ([LOT_abc123])", [])


def test_restoration():
    text = "Le lot 4 377 219 et l'hypothèque publiée sous le numéro 21 507 336."
    result = mask(text, KEY)
    assert LABEL.search(result.text)
    assert restore(result.text, result.table) == text
    assert restore("[LOT_ffffff] inconnue", result.table) == "[LOT_ffffff] inconnue"


def test_restoration_gives_the_shortest_form():
    text = "le lot numéro QUATRE MILLIONS TROIS CENT SOIXANTE-DIX-SEPT MILLE DEUX CENT DIX-NEUF "
    text += "(4 377 219), ou lot 4 377 219"
    result = mask(text, KEY)
    name = make_label("LOT", "4377219", KEY)
    assert restore(f"Le lot {name} est vendu.", result.table) == "Le lot 4 377 219 est vendu."


def test_missing_key_gives_a_clear_message(monkeypatch):
    monkeypatch.delenv("DEID_KEY", raising=False)
    with pytest.raises(SystemExit, match="DEID_KEY"):
        key_from_env()


# --- The annotated deeds ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("deed", "annotations"), load_deeds(DATA), ids=lambda v: getattr(v, "stem", "")
)
def test_annotated_numbers_absent_from_the_masked_text(deed, annotations):
    """Lots, registrations and minutes of 4 digits or more: none may remain."""
    result = mask(deed.read_text(encoding="utf-8"), KEY)
    values = {
        re.sub(r"\D", "", a.text.rsplit("(", 1)[-1])
        for a in annotations.entities
        if a.category in ("LOT", "INSCRIPTION", "MINUTE") and a.context is None
    }
    assert values
    # An annotated string without a context holds everywhere in the deed.
    assert not sorted(v for v in values if present(result.text, v))
    assert not LABEL.search(restore(result.text, result.table))
