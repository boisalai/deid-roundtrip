"""Numbers that identify a person. All fictitious, or published as samples."""

import pytest

from deid_roundtrip.masking import (
    Labels,
    combine,
    detect,
    entities_from_strings,
    mask,
    restore,
)


def found(text: str) -> list[tuple[str, str]]:
    return [(e.category, text[e.start : e.end]) for e in detect(text)]


@pytest.mark.parametrize(
    ("text", "number"),
    [
        # A fixed form is enough
        ("Carte ROUG 8403 0312.", "ROUG 8403 0312"),
        ("Carte DUBA84560919.", "DUBA84560919"),  # a woman: month 56
        ("carte roug84030312", "roug84030312"),
        ("Carte ROUG 8403\n0312.", "ROUG 8403\n0312"),
        ("releve_ROUG84030312.pdf", "ROUG84030312"),
        ("Permis R2512-030384-06.", "R2512-030384-06"),
        ("Permis R2512 030384 06.", "R2512 030384 06"),
        ("Licence W4512-12077-90312.", "W4512-12077-90312"),
        ("Véhicule 1HGCM82633A004352.", "1HGCM82633A004352"),
        ("Payé avec 4242 4242 4242 4242, exp. 12/28.", "4242 4242 4242 4242"),
        ("Payé avec 4242424242424242.", "4242424242424242"),
        ("Payé avec 3782 822463 10005.", "3782 822463 10005"),
        ("FR14 2004 1010 0505 0001 3M02 606 AU NOM DE", "FR14 2004 1010 0505 0001 3M02 606"),
        ("Serveur 192.168.12.40.", "192.168.12.40"),
        ("Adresse IP : 10.0.0.1", "10.0.0.1"),
        # Announced by a word
        ("Passeport canadien no AB123456.", "AB123456"),
        ("passport number GA 302914", "GA 302914"),
        ("Le compte 123456-7 est ouvert.", "123456-7"),
        ("numéro de compte à la Banque Nationale : 04-123-45", "04-123-45"),
        ("compte\n815-30212-\n1234567", "815-30212-\n1234567"),
        ("Transit : 30212", "30212"),
        ("Institution no 815", "815"),
        ("His social security number is 219-09-9999.", "219-09-9999"),
        ("Le NIP du système d'alarme est 4821.", "4821"),
        ("La plaque du camion est G12 ABC.", "G12 ABC"),
        # Passwords
        ("Mot de passe du portail : Erable!2026.", "Erable!2026"),
        ("Mot de passe : erable\nMerci", "erable"),
        ("mot de passe : « Pomme Verte »", "Pomme Verte"),
        ("The password is hunter2.", "hunter2"),
    ],
)
def test_identifiers(text, number):
    assert found(text) == [("IDENTIFIANT", number)]
    result = mask(text)
    assert restore(result.text, result.labels) == text


@pytest.mark.parametrize(
    "text",
    [
        "Le compte rendu 2025-2026 est prêt, compte tenu des 12 345 lecteurs.",
        "Le terrain compte 12 500 pieds carrés.",
        "Une institution financière de 450 employés, une succursale ouverte en 1987.",
        "Des planches de pin de 250 cm et une plaque commémorative de 1867.",
        "Le véhicule est immatriculé au Québec depuis 2019.",
        "Les années 2021 2022 2023 2024.",
        "L'article 108.1.3.1 du règlement et la clause 10.2.1.13 du contrat.",
        "La loi est sur https://www.exemple.gouv.qc.ca, ou sur http://exemple.ca/.",
        "Notre site : www.exemple.ca. Un autre : exemple.com.",
        "L'acheteur et/ou M.Roy/Mme Côté, le 1.2/3 et le km/h.",
        "Le mot de passe est obligatoire. Mot de passe : voir le courriel.",
        "Mon passeport est expiré depuis 2024.",
    ],
)
def test_what_only_looks_like_an_identifier(text):
    assert found(text) == []


@pytest.mark.parametrize(
    ("text", "link"),
    [
        ("Voir https://exemple.ca/clients/gilles-rousseau?id=4821.",
         "https://exemple.ca/clients/gilles-rousseau?id=4821"),
        ("Photos (https://photos.exemple.ca/a/Xk29fQz7), merci.",
         "https://photos.exemple.ca/a/Xk29fQz7"),
        ("Profil : www.linkedin.com/in/melanie-ouellet-4b21 !",
         "www.linkedin.com/in/melanie-ouellet-4b21"),
        ("Profil LinkedIn.com/in/melanie-ouellet", "LinkedIn.com/in/melanie-ouellet"),
        ("Plan : <https://exemple.ca/?dossier=roy>", "https://exemple.ca/?dossier=roy"),
        ("[Le plan](https://exemple.ca/plan_(roy))", "https://exemple.ca/plan_(roy)"),
        ("« https://exemple.ca/#roy »", "https://exemple.ca/#roy"),
        ("https://roy:Erable2026@exemple.ca", "https://roy:Erable2026@exemple.ca"),
        ("Lien : https://exemple.ca/clients/\ngilles-rousseau et la suite.",
         "https://exemple.ca/clients/\ngilles-rousseau"),
        ("Lien : https://exemple.ca/gilles-\nrousseau/acte.pdf.",
         "https://exemple.ca/gilles-\nrousseau/acte.pdf"),
        ("Lien : https://exemple.ca/roy\nMerci.", "https://exemple.ca/roy"),
        ("Article https://exemple.ca/fra/1504798011685/1542989671051",
         "https://exemple.ca/fra/1504798011685/1542989671051"),
    ],
)  # fmt: skip
def test_a_link_to_a_page_is_masked_whole(text, link):
    assert found(text) == [("IDENTIFIANT", link)]
    result = mask(text)
    assert link not in result.text and restore(result.text, result.labels) == text


def test_a_name_in_a_link_is_masked_with_it():
    """The name is written elsewhere too: before, it stayed readable in the link."""
    text = "Gilles Rousseau signe. Dossier : https://exemple.ca/clients/gilles-rousseau?id=4821."

    def model(text):
        strings = [("PERSONNE", "Gilles Rousseau"), ("PERSONNE", "gilles-rousseau")]
        return combine(text, detect(text), entities_from_strings(text, strings)[0])

    result = mask(text, detector=model)
    assert result.text == "[PERSONNE_1] signe. Dossier : [IDENTIFIANT_1]."
    assert restore(result.text, result.labels) == text


def test_what_another_rule_found_stays_its_own():
    assert found("Solde du compte payable le 14 mars 2026, au 418 555-0142 : 12 500 $.") == [
        ("DATE", "14 mars 2026"),
        ("TELEPHONE", "418 555-0142"),
        ("PRIX", "12 500 $"),
    ]


def test_same_number_written_another_way():
    text = "Le compte 123456-7. Au dos : 1234567."
    assert mask(text).text == "Le compte [IDENTIFIANT_1]. Au dos : [IDENTIFIANT_1b]."


def test_a_short_number_is_masked_only_where_it_is_announced():
    text = "Institution 815. Le bureau est au 815, rue des Pins."
    first = mask(text)
    assert first.text == "Institution [IDENTIFIANT_1]. Le bureau est au 815, rue des Pins."
    assert mask("Au 815, demain.", Labels(first.labels.entries)).text == "Au 815, demain."


@pytest.mark.parametrize(
    "number", ["+33 6 39 98 01 23", "+33 (0)6 39 98 01 23", "+44 20 7946 0958", "04 65 71 01 23"]
)
def test_phones_outside_north_america(number):
    text = f"Appelez au {number}, demain."
    assert found(text) == [("TELEPHONE", number)]
