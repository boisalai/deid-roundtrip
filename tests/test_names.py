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
