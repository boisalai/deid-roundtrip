"""Several ways to name one person, and values that the folder already knows."""

import pytest

from deid_roundtrip.masking import (
    LabelEntry,
    Labels,
    entities_from_strings,
    is_part_of,
    mask,
    mask_passage,
    restore,
)


def finds(*strings: tuple[str, str]):
    """A detector that finds these strings, as the model would give them."""
    return lambda text: entities_from_strings(text, list(strings))[0]


def people(*names: str):
    return finds(*(("PERSONNE", name) for name in names))


@pytest.mark.parametrize(
    ("short", "expected"),
    [
        ("rousseau", True),
        ("gilles", True),
        ("g. rousseau", True),
        ("rousseau g.", True),
        ("m. rousseau", True),  # Mister
        ("gilles rousseau", False),
        ("p. rousseau", False),
        ("anne rousseau", False),
        ("g.", False),
        ("m.", False),
    ],
)
def test_shorter_ways_to_write_a_name(short, expected):
    assert is_part_of(short, "gilles rousseau") is expected


def test_compound_names():
    assert is_part_of("j.-p. tremblay-auclair", "jean-philippe tremblay-auclair")
    assert is_part_of("van dyke", "peter van dyke")
    assert not is_part_of("tremblay", "jean-philippe tremblay-auclair")  # maybe someone else
    assert not is_part_of("jean roy", "jean paul roy")  # father and son


def test_one_person_keeps_one_number():
    text = "Rousseau arrive. Gilles ROUSSEAU signe, puis G. Rousseau part. Gilles revient."
    detector = people("Rousseau", "Gilles ROUSSEAU", "G. Rousseau", "Gilles")
    result = mask(text, detector=detector)
    assert result.text == (
        "[PERSONNE_1b] arrive. [PERSONNE_1] signe, puis [PERSONNE_1c] part. [PERSONNE_1d] revient."
    )
    assert restore(result.text, result.labels) == text


def test_two_people_with_the_same_last_name_stay_apart():
    text = "Léa ROY et Mathis ROY vendent. ROY signe. Léa part."
    result = mask(text, detector=people("Léa ROY", "Mathis ROY", "ROY", "Léa"))
    assert result.text == (
        "[PERSONNE_1] et [PERSONNE_2] vendent. [PERSONNE_3] signe. [PERSONNE_1b] part."
    )


def test_a_notary_with_the_same_last_name_is_a_doubt_too():
    detector = finds(("PERSONNE", "Léa ROY"), ("PROFESSIONNEL", "Paul ROY"), ("PERSONNE", "ROY"))
    result = mask("Léa ROY, devant Me Paul ROY. ROY signe.", detector=detector)
    assert result.text == "[PERSONNE_1], devant Me [PROFESSIONNEL_1]. [PERSONNE_2] signe."


def test_the_link_holds_in_the_next_document_until_there_is_a_doubt():
    first = mask("Gilles ROUSSEAU signe.", detector=people("Gilles ROUSSEAU"))
    second = mask("Rousseau paie.", first.labels, people("Rousseau"))
    assert second.text == "[PERSONNE_1b] paie."
    third = mask("Rousseau et Anne ROUSSEAU.", second.labels, people("Rousseau", "Anne ROUSSEAU"))
    assert third.text == "[PERSONNE_2] et [PERSONNE_3]."  # which Rousseau? nobody knows
    assert restore(second.text + third.text, third.labels) == (
        "Rousseau paie.Rousseau et Anne ROUSSEAU."
    )


def test_a_table_read_again_gives_the_same_labels():
    first = mask("Gilles ROY et ROY.", detector=people("Gilles ROY", "ROY"))
    again = Labels(dict(first.labels.entries))
    assert mask("ROY et Gilles ROY.", again, people("Gilles ROY", "ROY")).text == (
        "[PERSONNE_1b] et [PERSONNE_1]."
    )


def test_a_name_masked_by_hand_is_linked_too():
    first = mask("Gilles ROY signe. Roy part.", detector=lambda text: [])
    whole = mask_passage(first.text, first.labels, "PERSONNE", "Gilles ROY")
    assert mask_passage(whole.text, whole.labels, "PERSONNE", "Roy").text == (
        "[PERSONNE_1] signe. [PERSONNE_1b] part."
    )


# --- Memory of the folder -----------------------------------------------------------------

KNOWN = {
    "[PERSONNE_1]": LabelEntry("PERSONNE", "gilles rousseau", "Gilles ROUSSEAU"),
    "[PERSONNE_2]": LabelEntry("PERSONNE", "cote", "Côté"),
    "[ADRESSE_1]": LabelEntry("ADRESSE", "77, rue des pins-gris", "77, rue des Pins-Gris"),
    "[LOT_1]": LabelEntry("LOT", "4377219", "4 377 219"),
    "[LOT_2]": LabelEntry("LOT", "245", "245"),
    "[PRIX_1]": LabelEntry("PRIX", "345000", "345 000 $"),
}


def nothing(text):
    return []


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Reçu de Gilles Rousseau.", "Reçu de [PERSONNE_1]."),
        ("au 77, rue des\nPins-Gris", "au [ADRESSE_1]"),
        ("Dossier 4 377 219", "Dossier [LOT_1]"),
        ("Côté vend, à côté du parc", "[PERSONNE_2] vend, à côté du parc"),
        ("245 pages, 345 000 habitants", "245 pages, 345 000 habitants"),
    ],
)
def test_the_folder_remembers_what_the_model_misses(text, expected):
    assert mask(text, Labels(dict(KNOWN)), nothing).text == expected


def test_a_known_value_never_cuts_a_longer_detection():
    table = {"[PERSONNE_1]": LabelEntry("PERSONNE", "rousseau", "Rousseau")}
    street = finds(("ADRESSE", "12, rue Rousseau"))
    assert mask("au 12, rue Rousseau", Labels(dict(table)), street).text == "au [ADRESSE_1]"
    # The model saw only a part of what the folder knows: the longer value wins.
    result = mask("Gilles ROUSSEAU signe.", Labels(dict(KNOWN)), people("ROUSSEAU"))
    assert result.text == "[PERSONNE_1] signe."


# --- A name that is also an ordinary word -------------------------------------------------


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("M. Côté habite à côté.", "M. [PERSONNE_1] habite à côté."),
        ("M. Côté, puis m. côté, à côté.", "M. [PERSONNE_1], puis m. [PERSONNE_1b], à côté."),
        # Nothing else in the text: in doubt, mask.
        ("bonjour, c'est côté qui parle", "bonjour, c'est [PERSONNE_1] qui parle"),
    ],
)
def test_an_ordinary_word_stays_readable(text, masked):
    result = mask(text, detector=people("Côté"))
    assert result.text == masked
    assert restore(result.text, result.labels) == text


def test_a_word_missing_from_the_list_is_masked_and_comes_back_as_it_was():
    text = "Mme Cerise mange une cerise."
    result = mask(text, detector=people("Cerise"))
    assert result.text == "Mme [PERSONNE_1] mange une [PERSONNE_1b]."
    assert restore(result.text, result.labels) == text


def test_a_name_masked_by_hand_spares_the_ordinary_word():
    result = mask_passage("M. Côté habite à côté.", Labels(), "PERSONNE", "Côté")
    assert result.text == "M. [PERSONNE_1] habite à côté."


# --- Nothing sticks out -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "names", "masked"),
    [
        ("Vente_ROUSSEAU_Gilles.pdf", ["ROUSSEAU_Gilles"], "Vente_[PERSONNE_1].pdf"),
        ("Gilles Rousseau, vente_gilles_rousseau.pdf", ["Gilles Rousseau"],
         "[PERSONNE_1], vente_[PERSONNE_1b].pdf"),
        ("offre-ouellet-2026.docx", ["ouellet"], "offre-[PERSONNE_1]-2026.docx"),
        ("Mme Roy-Côté signe.", ["Côté"], "Mme [PERSONNE_1] signe."),
        ("Mme Roy-Côté signe.", ["Roy"], "Mme [PERSONNE_1] signe."),
        ("À Sainte-Anne-de-Beaupré.", ["Sainte-Anne"], "À [PERSONNE_1]."),
        ("À Saint-Pierre-de-l'Île-d'Orléans.", ["Orléans"], "À [PERSONNE_1]."),
    ],
)  # fmt: skip
def test_names_cut_at_an_underscore_or_a_hyphen(text, names, masked):
    result = mask(text, detector=people(*names))
    assert result.text == masked
    assert restore(result.text, result.labels) == text


def test_the_path_of_a_file_keeps_its_backslash():
    text = r"Voir C:\Users\Ouellet\Documents\Rousseau."
    result = mask(text, detector=people("Ouellet", "Rousseau"))
    assert result.text == r"Voir C:\Users\[PERSONNE_1]\Documents\[PERSONNE_2]."
    assert restore(result.text, result.labels) == text
    assert restore(r"Voir \[PERSONNE\_1\].", result.labels) == "Voir Ouellet."


def test_an_address_cut_at_a_hyphen():
    detector = finds(("ADRESSE", "77 rue des Pins"))
    assert mask("Photo 77 rue des Pins-Gris.jpg", detector=detector).text == "Photo [ADRESSE_1].jpg"


def test_two_values_that_overlap_in_part():
    text = "Payable à Gilles ROUSSEAU ET FILS INC., puis à Gilles ROUSSEAU."
    detector = finds(("PERSONNE", "Gilles ROUSSEAU"), ("SOCIETE", "ROUSSEAU ET FILS INC."))
    result = mask(text, detector=detector)
    assert result.text == "Payable à [SOCIETE_1], puis à [PERSONNE_1]."
    assert restore(result.text, result.labels) == text


def test_a_known_value_that_overlaps_in_part_leaves_nothing_readable():
    known = mask("ROUSSEAU ET FILS INC.", detector=finds(("SOCIETE", "ROUSSEAU ET FILS INC.")))
    result = mask("Gilles ROUSSEAU ET FILS INC.", known.labels, people("Gilles ROUSSEAU"))
    assert result.text == "[SOCIETE_2]"


@pytest.mark.parametrize(
    "name",
    ["García", "MUÑOZ", "João", "Dvořák", "Strauß", "Ángel", "Nguyễn", "Şahin", "Œuvray", "Søren"],
)
def test_a_name_with_any_accent_is_masked(name):
    """By the model, by hand, then in the next document of the folder; it comes back as it was."""
    text = f"Mme {name} signe, puis {name.upper()} paie."
    found, rejected = entities_from_strings(text, [("PERSONNE", name)])
    assert len(found) == 2 and not rejected
    by_hand = mask_passage(text, Labels(), "PERSONNE", name)
    capitals = "[PERSONNE_1b]" if "ß" in name else "[PERSONNE_1]"  # STRAUSS: other letters
    assert by_hand.text == f"Mme [PERSONNE_1] signe, puis {capitals} paie."
    alone = f"Mme {name} signe."
    again = mask(alone, Labels(by_hand.labels.entries), lambda _: [])
    assert again.text == "Mme [PERSONNE_1] signe." and restore(again.text, again.labels) == alone


def test_an_accent_that_the_model_or_the_text_lost():
    for given, text in (("Garcia", "Mme García signe."), ("Strauss", "Mme Strauß signe.")):
        assert len(entities_from_strings(text, [("PERSONNE", given)])[0]) == 1
        other = text.replace(text.split()[1], given)
        assert len(entities_from_strings(other, [("PERSONNE", text.split()[1])])[0]) == 1


def test_a_compound_name_goes_on_with_any_capital():
    text = "Mme Novák-Šimková signe."
    found, _ = entities_from_strings(text, [("PERSONNE", "Novák")])
    assert [text[e.start : e.end] for e in found] == ["Novák-Šimková"]


# --- Characters that OCR confuses ---------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "passage", "masked"),
    [
        ("Appartement 11 de la ville de Gilles, elle. Il part.", "11",
         "Appartement [NUMERO_1] de la ville de Gilles, elle. Il part."),
        ("Lise Roy et Ilse Braun signent.", "Lise", "[NUMERO_1] Roy et Ilse Braun signent."),
        ("Élie vend. Elle signe.", "Élie", "[NUMERO_1] vend. Elle signe."),
        ("Le 110, un ballon.", "110", "Le [NUMERO_1], un ballon."),
    ],
)  # fmt: skip
def test_an_ordinary_word_is_not_a_misread_one(text, passage, masked):
    """By hand, by the model, then by the memory of the folder."""
    by_hand = mask_passage(text, Labels(), "NUMERO", passage)
    assert by_hand.text == masked and restore(by_hand.text, by_hand.labels) == text
    if len(passage) > 2:  # below, only a person can ask for it
        assert mask(text, detector=finds(("NUMERO", passage))).text == masked
        assert mask(text, Labels(by_hand.labels.entries), nothing).text == masked


@pytest.mark.parametrize(
    ("name", "misread"),
    [
        ("Gilles", "Gi1les"),
        ("Gilles", "GiIles"),
        ("Gilles", "GlLLES"),
        ("Denis", "DENlS"),
        ("Leroi", "LEROl"),
        ("Isabelle", "lsabelle"),
        ("Olivier", "0livier"),
        ("Wi11iam", "William"),
        ("610", "61O"),
        ("Gilles Roy", "GiIIes Roy"),
        ("Élie Roy", "Élle Roy"),  # two words: no ordinary text looks like that
        ("77, rue de la Côte", "77, rue de Ia Côte"),
    ],
)
def test_a_misread_name_is_still_masked(name, misread):
    text = f"Voir {name}, puis {misread}."
    result = mask_passage(text, Labels(), "NUMERO", name)
    assert result.text == "Voir [NUMERO_1], puis [NUMERO_1b]."
    assert restore(result.text, result.labels) == text


# --- Each way of writing comes back as it was ---------------------------------------------


@pytest.mark.parametrize(
    ("text", "category", "passage", "masked"),
    [
        ("Casier 2O1 et casier 201.", "NUMERO", "2O1",
         "Casier [NUMERO_1] et casier [NUMERO_1b]."),
        ("M. Côté signe. Cote officielle : 12.", "PERSONNE", "Côté",
         "M. [PERSONNE_1] signe. [PERSONNE_1b] officielle : 12."),
        ("Mme Muñoz, ou Munoz.", "PERSONNE", "Muñoz", "Mme [PERSONNE_1], ou [PERSONNE_1b]."),
        ("Mme Strauß, ou Strauss.", "PERSONNE", "Strauß", "Mme [PERSONNE_1], ou [PERSONNE_1b]."),
        ("Code aB7, code AB7.", "NUMERO", "aB7", "Code [NUMERO_1], code [NUMERO_1b]."),
        ("L'infirmière. Infirmière à Lévis.", "NUMERO", "infirmière",
         "L'[NUMERO_1]. [NUMERO_1b] à Lévis."),
    ],
)  # fmt: skip
def test_two_ways_of_writing_have_two_labels(text, category, passage, masked):
    result = mask_passage(text, Labels(), category, passage)
    assert result.text == masked and restore(masked, result.labels) == text
    # The same labels in the next copy, once the table was read again.
    assert mask_passage(text, Labels(result.labels.entries), category, passage).text == masked


def test_capitals_and_line_breaks_do_not_make_another_label():
    text = "Gérard PELLETIER, GÉRARD PELLETIER, Gérard\nPelletier et GÉRARD PELLE-\nTIER."
    result = mask_passage(text, Labels(), "PERSONNE", "Gérard Pelletier")
    assert result.text == "[PERSONNE_1], [PERSONNE_1], [PERSONNE_1] et [PERSONNE_1]."


def test_a_table_made_before_keeps_its_labels():
    table = {"[PERSONNE_1]": LabelEntry("PERSONNE", "munoz", "Muñoz")}
    result = mask("Muñoz, puis MUNOZ.", Labels(table), nothing)
    assert result.text == "[PERSONNE_1], puis [PERSONNE_1b]."


# --- Names of two letters -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "names", "masked"),
    [
        ("Mme Mei Li et M. Ng signent. Li paie, Ng aussi.", ["Mei Li", "Li", "Ng"],
         "Mme [PERSONNE_1] et M. [PERSONNE_2] signent. [PERSONNE_1b] paie, [PERSONNE_2] aussi."),
        # Whole words, with their capital: neither a part of a word, nor "li", nor the lot L1.
        ("M. Li habite Lille. Le lot L1, 10 li, Wi-Fi, Ali et LIT.", ["Li"],
         "M. [PERSONNE_1] habite Lille. Le lot L1, 10 li, Wi-Fi, Ali et LIT."),
        # A name that is also a small word: only after a title.
        ("M. Le vend. Le prix est payé. LE NOTAIRE, le 3.", ["Le"],
         "M. [PERSONNE_1] vend. Le prix est payé. LE NOTAIRE, le 3."),
        ("Mme An signe. An 2026, une fois par an.", ["An"],
         "Mme [PERSONNE_1] signe. An 2026, une fois par an."),
        ("Mme Mei-Li signe.", ["Li"], "Mme [PERSONNE_1] signe."),
    ],
)  # fmt: skip
def test_a_name_of_two_letters(text, names, masked):
    result = mask(text, detector=people(*names))
    assert result.text == masked and restore(masked, result.labels) == text
    # The folder looks for it in the next document, under the same conditions.
    assert mask(text, Labels(result.labels.entries), nothing).text == masked


def test_two_letters_are_enough_for_a_name_only():
    text = "Voir Li, 12 et QC."
    found, rejected = entities_from_strings(
        text, [("SOCIETE", "Li"), ("ADRESSE", "12"), ("LIEU", "QC"), ("PERSONNE", "L")]
    )
    assert not found and len(rejected) == 4


def test_a_small_word_given_as_a_name_is_told_to_the_reader():
    _, rejected = entities_from_strings("Le prix est payé.", [("PERSONNE", "Le")])
    assert rejected == [("PERSONNE", "Le")]


def test_two_letters_masked_by_hand():
    for passage, category in (("Li", "PERSONNE"), ("11", "NUMERO"), ("ab", "NUMERO")):
        text = f"Voir {passage} ici."
        assert mask_passage(text, Labels(), category, passage).text == f"Voir [{category}_1] ici."


# --- Hyphens ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "name", "masked"),
    [
        ("Jean-Pierre Roy signe. Jean Pierre Roy part.", "Jean-Pierre Roy",
         "[PERSONNE_1] signe. [PERSONNE_1b] part."),
        ("Anne Marie Roy signe. Anne-Marie ROY part.", "Anne Marie Roy",
         "[PERSONNE_1] signe. [PERSONNE_1b] part."),
        # A line break is no other way of writing.
        ("Jean-Pierre Roy, Jean-\nPierre Roy, Jean-Pierre\nRoy", "Jean-Pierre Roy",
         "[PERSONNE_1], [PERSONNE_1], [PERSONNE_1]"),
    ],
)  # fmt: skip
def test_a_name_with_or_without_its_hyphen(text, name, masked):
    result = mask(text, detector=people(name))
    assert result.text == masked
    assert restore(masked, result.labels) == text.replace("-\n", "-").replace("\n", " ")


def test_a_name_without_its_hyphen_in_another_document():
    first = mask("Jean-Pierre Roy signe.", detector=people("Jean-Pierre Roy"))
    second = mask("Jean Pierre Roy part.", first.labels, people("Jean Pierre Roy"))
    assert second.text == "[PERSONNE_1b] part."
    assert mask("Jean Pierre Roy part.", first.labels, nothing).text == "[PERSONNE_1b] part."
