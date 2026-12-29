"""Rules, labels, verification, restoration. Offline."""

import re
from pathlib import Path

import pytest

from deid_roundtrip.evaluation import load_deeds
from deid_roundtrip.masking import (
    LABEL,
    TEXTUAL,
    Entity,
    IncompleteMasking,
    LabelConflict,
    Labels,
    combine,
    detect,
    entities_from_strings,
    form_suffix,
    mask,
    rejoin_split_words,
    restore,
    verify,
)

DATA = Path(__file__).parent.parent / "data"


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
    assert categories("Total : 046 454 287.") == []
    # Announced by its name, a number with a typing error still points to someone.
    assert categories("NAS : 046 454 287.") == ["NAS"]


def test_sin_in_one_block_requires_a_context():
    assert categories("numéro d'assurance sociale 046454286") == ["NAS"]
    assert categories("référence 046454286") == []


def test_date_of_birth_after_ne_le():
    texts = {
        "Léa GAUTHIER, mineure, née le trois juin deux mille onze, domiciliée": "trois juin deux "
        "mille onze",
        "Kevin NGUYEN, né le 3 mars 1984 à Rimouski ;": "3 mars 1984",
        "The buyer, born on June 1, 1990, resides": "June 1, 1990",
    }
    for text, date in texts.items():
        entities = detect(text)
        assert [(e.category, text[e.start : e.end]) for e in entities] == [("DATE_NAISSANCE", date)]
    assert categories("Avis donné le 3 mars 2026.") == ["DATE"]
    for text in ("Il ne le sait pas, dit-il.", "né le notaire"):
        assert categories(text) == []


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("Date de naissance : 14 mars 1980.", "Date de naissance : [DATE_NAISSANCE_1]."),
        ("Date de naissance de M. Roy (aaaa-mm-jj)\n1980-03-14", "Date de naissance de M. Roy"
         " (aaaa-mm-jj)\n[DATE_NAISSANCE_1]"),
        ("Date de naissance : 14/03/80", "Date de naissance : [DATE_NAISSANCE_1]"),
        ("DDN 19800314, DOB: 03/14/1980", "DDN [DATE_NAISSANCE_1], DOB: [DATE_NAISSANCE_2]"),
        ("Date of birth: March 14, 1980", "Date of birth: [DATE_NAISSANCE_1]"),
        ("Née le 3 mars\n1980 à Lévis.", "Née le [DATE_NAISSANCE_1] à Lévis."),
        ("née le 14.03.1980", "née le [DATE_NAISSANCE_1]"),
        ("Né(e) le : 14 mars 1980", "Né(e) le : [DATE_NAISSANCE_1]"),
        ("né à Lévis, le 14 mars 1980, et", "né à Lévis, le [DATE_NAISSANCE_1], et"),
        ("born in Lévis on March 14, 1980", "born in Lévis on [DATE_NAISSANCE_1]"),
        ("née en mars 1980", "née en [DATE_NAISSANCE_1]"),
        # The death is another date; the other child is another birth.
        ("Né le 3 mars 1930 et décédé le 4 avril 2020 à Lévis.",
         "Né le [DATE_NAISSANCE_1] et décédé le [DATE_1] à Lévis."),
        ("nés respectivement le 3 mars 2010 et le 4 avril 2012",
         "nés respectivement le [DATE_NAISSANCE_1] et le [DATE_NAISSANCE_2]"),
        # The same day written otherwise would give the date of birth away.
        ("Né le 14 mars 1980. Dossier ouvert (1980-03-14).",
         "Né le [DATE_NAISSANCE_1]. Dossier ouvert ([DATE_NAISSANCE_2])."),
        ("Marie Roy, née Tremblay, signe le 3 mars 2026.",
         "Marie Roy, née Tremblay, signe le [DATE_1]."),
        ("Mme Roy, née à Lévis, a comparu le 3 mars 2026.",
         "Mme Roy, née à Lévis, a comparu le [DATE_1]."),
        ("née à Lévis (Québec), Canada, le 14 mars 1980",
         "née à Lévis (Québec), Canada, le [DATE_NAISSANCE_1]"),
        ("Naissance : 14 mars 1980", "Naissance : [DATE_NAISSANCE_1]"),
        ("Certificat de naissance délivré le 14 mars 2026.",
         "Certificat de naissance délivré le [DATE_1]."),
        ("né à Lévis, décédé le 3 mars 2026", "né à Lévis, décédé le [DATE_1]"),
        ("Date de naissance : inconnue. Signé le 3 mars 2026.",
         "Date de naissance : inconnue. Signé le [DATE_1]."),
    ],
)  # fmt: skip
def test_a_date_of_birth_is_never_a_plain_date(text, masked):
    result = mask(text)
    assert result.text == masked and restore(masked, result.labels) == text


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("NAS 046.454.286", "NAS [NAS_1]"),
        ("NAS\t046\t454\t286", "NAS\t[NAS_1]"),
        ("N.A.S. : 046/454/286", "N.A.S. : [NAS_1]"),
        ("NAS : 0 4 6  4 5 4  2 8 6", "NAS : [NAS_1]"),
        ("Numéro d'assurance sociale\n046454286", "Numéro d'assurance sociale\n[NAS_1]"),
        ("SIN no. 046 454-287", "SIN no. [NAS_1]"),
        ("Voir 046.454.286 au dossier.", "Voir [NAS_1] au dossier."),
        ("Tél. 418/555-0199", "Tél. [TELEPHONE_1]"),
        ("Tél. 418 - 555 - 0199", "Tél. [TELEPHONE_1]"),
        # The same number in another form.
        ("Le lot 4 377 219. Voir 4.377.219.", "Le lot [LOT_1]. Voir [LOT_1b]."),
        ("lots 1.234.567 et 4.377.219 du cadastre", "lots [LOT_1] et [LOT_2] du cadastre"),
        ("Tél. 418 555-0199 ou 418/555-0199.", "Tél. [TELEPHONE_1] ou [TELEPHONE_1b]."),
        ("Prix : 100 000 $, soit 100.000 dollars.", "Prix : [PRIX_1], soit [PRIX_1b]."),
        ("Solde de 1.500,00 $.", "Solde de [PRIX_1]."),
        # No social insurance number.
        ("L'adresse 192.168.100.200 et la version 046.454.286.1", None),
        ("Le NAS du serveur a 12 disques et 4 ports.", None),
        ("Surface de 1.500 m et rapport de 2.250", None),
    ],
)  # fmt: skip
def test_numbers_in_unusual_forms(text, masked):
    result = mask(text)
    if masked is None:
        assert not {"NAS", "TELEPHONE", "PRIX"} & {e.category for e in result.entities}
    else:
        assert result.text == masked
    assert restore(result.text, result.labels) == text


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
    result = mask(text)
    assert result.text == "comme étant le lot numéro [LOT_1] du cadastre du Québec."


def test_lot_in_english():
    text = (
        "known as lot number TWO MILLION ONE HUNDRED SIXTY THOUSAND EIGHT HUNDRED AND FIVE "
        "(2 160 805) of the Cadastre of Québec"
    )
    result = mask(text)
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
    assert categories(text) == ["INSCRIPTION", "DATE", "MINUTE", "NEQ", "MINUTE"]


def test_registration_in_a_list_or_an_index():
    text = "Inscriptions radiées :\n\n- 18 402 664 — Hypothèque\n3 118 502      Servitude (radiée)"
    assert categories(text) == ["INSCRIPTION", "INSCRIPTION"]


def test_measures_and_civic_numbers_stay():
    text = (
        "Le lot 4 377 219, d'une superficie de 22 400 m², portant le numéro 77, rue des "
        "Pins-Gris, est vendu pour 335 000,00 $ ; solde de l'hypothèque : 88 412,57 $."
    )
    result = mask(text)
    assert result.text == (
        "Le lot [LOT_1], d'une superficie de 22 400 m², portant le numéro 77, rue des "
        "Pins-Gris, est vendu pour [PRIX_1] ; solde de l'hypothèque : [PRIX_2]."
    )


def test_ocr_line_breaks():
    text = (
        "le lot nu-\nméro CINQ MILLIONS HUIT CENT SOIXANTE-DIX MILLE QUA-\nTRE CENT DOUZE "
        "(5 870 412) du cadastre ; DONT ACTE sous le numéro SEPT MIL-\nLE DEUX CENT QUATRE "
        "(7 204) des minutes ; certificat sous le numéro 21 908 de ses minu-\ntes."
    )
    result = mask(text)
    assert [e.category for e in result.entities] == ["LOT", "MINUTE", "MINUTE"]
    for word in ("CINQ", "QUA-", "SEPT", "MIL-", "21 908"):
        assert word not in result.text


# --- Labels, consistency, verification, restoration ---------------------------------------


def test_labels_are_numbered_in_order_of_appearance():
    result = mask("Le lot 4 377 219 et le lot 4 377 220, puis la minute 7 204 et le lot 4377219.")
    assert (
        result.text
        == "Le lot [LOT_1] et le lot [LOT_2], puis la minute [MINUTE_1] et le lot [LOT_1b]."
    )


def test_a_folder_keeps_its_labels_from_one_document_to_the_next():
    first = mask("le lot 4 377 219")
    second = mask("le lot 4 377 220, voisin du lot 4 377 219 ou 4377219", first.labels)
    assert second.text == "le lot [LOT_2], voisin du lot [LOT_1] ou [LOT_1b]"
    assert list(first.labels.entries) == ["[LOT_1]"]  # the table received is left as it was
    # A table read back from a file gives the same labels.
    again = mask("lots 4377219, 4 377 219 et 4377220", Labels(second.labels.entries))
    assert again.text == "lots [LOT_1b], [LOT_1] et [LOT_2b]"
    # It goes on with the next number, even with a gap.
    del second.labels.entries["[LOT_1]"]
    assert mask("lot 5 000 111", Labels(second.labels.entries)).text == "lot [LOT_3]"


def test_every_spelling_of_a_value_is_masked():
    text = "Le lot 4 377 219 est vendu. Voir le plan 4377219 annexé."
    assert mask(text).text == "Le lot [LOT_1] est vendu. Voir le plan [LOT_1b] annexé."


def test_verification_blocks_a_remaining_value():
    with pytest.raises(IncompleteMasking):
        verify("lot [LOT_1] ; rappel : 4377219", [Entity(4, 13, "LOT", "4377219")])
    with pytest.raises(IncompleteMasking):
        verify("signé le [DATE_1], soit le 14 mars 2026", [Entity(9, 20, "DATE", "2026-03-14")])


def test_verification_blocks_a_remaining_spelled_out_number():
    with pytest.raises(IncompleteMasking, match="spelled-out"):
        verify("le lot numéro QUATRE MILLIONS ([LOT_1])", [])


def test_a_text_that_already_holds_a_label_is_refused():
    for text in ("Voir [LOT_1] et le lot 4 377 219.", "remplace PERSONNE_2 par son nom"):
        with pytest.raises(LabelConflict):
            mask(text)
    assert mask("Voir l'annexe [ANNEXE_1] et la note [1].").entities == []


def test_restoration():
    text = "Le lot 4 377 219 et l'hypothèque publiée sous le numéro 21 507 336."
    result = mask(text)
    assert LABEL.search(result.text)
    assert restore(result.text, result.labels) == text
    assert restore("le lot LOT_1", result.labels) == "le lot 4 377 219"  # brackets dropped
    assert restore("[LOT_9] inconnue, [LOT_12]", result.labels) == "[LOT_9] inconnue, [LOT_12]"


def test_label_1_is_not_taken_for_label_10():
    lots = [f"4 377 {n}" for n in range(200, 212)]
    result = mask("les lots " + ", ".join(lots))
    assert result.text.endswith("[LOT_10], [LOT_11], [LOT_12]")
    assert restore("[LOT_1] puis [LOT_10]", result.labels) == "4 377 200 puis 4 377 209"


def test_each_form_of_a_number_has_its_own_label():
    text = "le lot numéro QUATRE MILLIONS TROIS CENT SOIXANTE-DIX-SEPT MILLE DEUX CENT DIX-NEUF "
    text += "(4 377 219), ou lot 4 377 219"
    result = mask(text)
    assert result.text == "le lot numéro [LOT_1], ou lot [LOT_1b]"
    assert restore(result.text, result.labels) == text
    assert restore("[LOT_1c]", result.labels) == "[LOT_1c]"  # unknown form: never guessed


def test_line_breaks_do_not_make_a_new_form():
    result = mask("le lot 2 287\n634, soit le lot 2 287 634")
    assert result.text == "le lot [LOT_1], soit le lot [LOT_1]"
    assert result.labels.entries["[LOT_1]"].surface == "2 287 634"  # without the line break


def test_suffixes_after_z():
    assert [form_suffix(n) for n in (0, 1, 25, 26, 27, 52)] == ["", "b", "z", "aa", "ab", "ba"]


# --- Québec, city or province ---------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "au 88, avenue du Petit-Bois, {} (Québec) G1R 0Z2",
        "notaire à {}, province de Québec",
        "circonscription foncière de {}, du cadastre du Québec",
        "sur le territoire de la Ville de {} ;",
        "within the territory of the City of {}, Province of Québec",
        "COUR SUPÉRIEURE — DISTRICT DE {}",
        "au 1450, chemin Sainte-Foy, {} G1S 2J4",
    ],
)
def test_the_city_of_quebec_is_masked(text):
    for city in ("Québec", "QUÉBEC", "Qué-\nbec"):
        places = [e for e in detect(text.format(city)) if e.category == "LIEU"]
        assert [text.format(city)[e.start : e.end] for e in places] == [city]
        assert "[LIEU_1]" in mask(text.format(city)).text


def test_the_province_of_quebec_stays():
    for text in (
        "le lot vendu du cadastre du Québec, à Lévis (Québec)",
        "Loi sur les sociétés par actions du Québec",
        "taxe de vente du Québec (TVQ)",
        "Business Corporations Act (Québec)",
        "9387-2214 QUÉBEC INC.",
        "Lévis, Québec G6V",
        "province de Québec",
    ):
        assert detect(text) == []


def test_streets_without_a_number():
    streets = {
        "situé en bordure du chemin du Rang-Trois, à Alma": "chemin du Rang-Trois",
        "en bordure de la rue des Goélands, à Alma": "rue des Goélands",
        "le long de la rue\nSaint-Germain Est.": "rue\nSaint-Germain Est",
        "sur le boulevard de l'Anse-aux-\nCoques": "boulevard de l'Anse-aux-\nCoques",
    }
    for text, street in streets.items():
        assert [(e.category, text[e.start : e.end]) for e in detect(text)] == [("LIEU", street)]
    for text in (
        "au 412, rue des Érables-Rouges",  # an address: left to the LLM
        "au 61O, rue\ndes Cerisiers",
        "les numéros 2045 et 2047, boulevard des Chênes-Verts",
        "une hypothèque de premier rang. Le Vendeur",
        "prendra rang après l'hypothèque",
        "41, Fernhollow Avenue, Montréal",
        "un droit de passage sur le chemin d'accès",
    ):
        assert detect(text) == []


@pytest.mark.parametrize(
    ("string", "name"),
    [
        ("Les Îles-de-la-Madeleine", "Îles-de-la-Madeleine"),
        ("circonscription foncière des Îles-de-la-Madeleine", "Îles-de-la-Madeleine"),
        ("Ville de Laval", "Laval"),
        ("Municipalité de La Pêche", "La Pêche"),
        ("Registration Division of Montréal", "Montréal"),
        ("Villeray", "Villeray"),
    ],
)
def test_a_place_is_searched_by_its_name_alone(string, name):
    text = f"{string}, ou encore {name}"
    entities, _ = entities_from_strings(text, [("LIEU", string)])
    assert [text[e.start : e.end] for e in entities] == [name] * 2
    assert len({e.value for e in entities}) == 1


def test_verification_blocks_the_remaining_city_of_quebec():
    city = [Entity(9, 15, "LIEU", "quebec")]
    with pytest.raises(IncompleteMasking):
        verify("notaire à [LIEU_1], né à Québec", city)
    verify("notaire à [LIEU_1], province de Québec", city)


# --- The annotated deeds ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("deed", "annotations"), load_deeds(DATA), ids=lambda v: getattr(v, "stem", "")
)
def test_annotated_numbers_absent_from_the_masked_text(deed, annotations):
    """Lots, registrations and minutes of 4 digits or more: none may remain."""
    result = mask(deed.read_text(encoding="utf-8"))
    values = {
        re.sub(r"\D", "", a.text.rsplit("(", 1)[-1])
        for a in annotations.entities
        if a.category in ("LOT", "INSCRIPTION", "MINUTE") and a.context is None
    }
    assert values
    # An annotated string without a context holds everywhere in the deed.
    assert not sorted(v for v in values if present(result.text, v))
    assert not LABEL.search(restore(result.text, result.labels))


def one_line(text: str) -> str:
    return " ".join(rejoin_split_words(text).split())


@pytest.mark.parametrize(
    ("deed", "annotations"), load_deeds(DATA), ids=lambda v: getattr(v, "stem", "")
)
def test_deed_masked_then_restored(deed, annotations):
    text = deed.read_text(encoding="utf-8")
    # Rules alone: numbers, prices and dates come back word for word, apart from line breaks.
    result = mask(text)
    assert one_line(restore(result.text, result.labels)) == one_line(text)

    # With the annotations playing the LLM: no name is left, and only its case may change.
    strings = [(a.category, a.text) for a in annotations.entities if a.category in TEXTUAL]
    result = mask(
        text, detector=lambda t: combine(t, detect(t), entities_from_strings(t, strings)[0])
    )
    assert not [
        a.text
        for a in annotations.entities
        if a.category in TEXTUAL and a.context is None and a.text in result.text
    ]
    before, after = (
        re.sub(r"[\s-]", "", t).lower() for t in (text, restore(result.text, result.labels))
    )
    assert after == before


# --- Names that touch a note mark, or cut at the end of a line ----------------------------


@pytest.mark.parametrize(
    ("text", "string", "expected"),
    [
        ("à Lévis.1Jean ROY vend", "Jean ROY", "à Lévis.1[] vend"),
        ("Jean ROY2 vend", "Jean ROY", "[]2 vend"),
        ("Jean ROYER vend", "Jean ROY", "Jean ROYER vend"),  # another name
        ("Jean ROY-\nCÔTÉ vend", "Jean ROY-", "[] vend"),
        ("Jean ROY-\nCÔTÉ vend", "Jean ROY", "[] vend"),
        ("Jean ROY-CÔTÉ vend", "Jean ROY-", "[] vend"),
        ("Jean ROY -\nle vendeur", "Jean ROY", "[] -\nle vendeur"),  # a dash, not a hyphen
    ],
)
def test_a_name_is_found_whole(text, string, expected):
    entities, _ = entities_from_strings(text, [("PERSONNE", string)])
    for e in sorted(entities, key=lambda e: -e.start):
        text = text[: e.start] + "[]" + text[e.end :]
    assert text == expected
