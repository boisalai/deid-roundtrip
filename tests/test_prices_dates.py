"""Prices and dates, in digits or spelled out. Offline."""

import pytest

from deid_roundtrip.masking import mask, restore
from deid_roundtrip.prices_dates import find_dates, find_prices
from deid_roundtrip.words import number_from_words


@pytest.mark.parametrize(
    ("words", "value"),
    [
        ("QUATRE-VINGT-DIX-SEPT", 97),
        ("TROIS CENT QUARANTE-CINQ MILLE", 345_000),
        ("UN MILLION SIX CENT QUARANTE-CINQ MILLE", 1_645_000),
        ("DEUX CENT SOI-\nXANTE-QUATRE MILLE NEUF CENTS", 264_900),
        ("mil neuf cent quatre-vingt-\ndix-sept", 1997),
        ("ONE MILLION ONE HUNDRED AND EIGHTY-FIVE THOUSAND", 1_185_000),
        ("nineteen ninety-seven", 1997),
        ("twenty twenty-six", 2026),
        ("deux chevaux", None),
    ],
)
def test_number_from_words(words, value):
    assert number_from_words(words) == value


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("345 000,00 $", "345000"),
        ("345\u00a0000 $", "345000"),
        ("$345,000.00", "345000"),
        ("34,95 $", "34.95"),
        ("345 000 dollars", "345000"),
        ("5 000 \\$", "5000"),
        ("1,2 million de dollars", "1200000"),
        ("350 k$", "350000"),
        ("$1.5M", "1500000"),
        ("dix mille dollars", "10000"),
        ("cent dollars et cinquante cents", "100.5"),
        ("TROIS CENT MILLE DOLLARS (300 000,00 $)", "300000"),
        ("trois cent mille (300 000 $)", "300000"),
        ("DEUX CENT TRENTE-QUATRE DOLLARS ET CINQUANTE CENTS (234,50 $)", "234.5"),
        ("ONE MILLION DOLLARS ($1,000,000.00)", "1000000"),
    ],
)
def test_price_masked_whole(text, value):
    result = mask(f"au prix de {text}, payé")
    assert result.text == "au prix de [PRIX_1], payé"
    assert result.labels.entries["[PRIX_1]"].value == value
    assert restore(result.text, result.labels) == f"au prix de {text}, payé"


def test_same_price_same_number_even_without_its_sign():
    text = "CENT MILLE DOLLARS (100 000,00 $), soit $100,000 ; total 100 000,00 ; lot 100"
    result = mask(text)
    assert result.text == "[PRIX_1], soit [PRIX_1b] ; total [PRIX_1c] ; lot [LOT_1]"
    assert restore(result.text, result.labels) == text


def test_euros_are_not_dollars():
    text = "MILLE CINQ CENTS EUROS (1 500 €), soit € 1,500 ; puis 1 500 euros et 1 500 $"
    result = mask(text)
    assert result.text == "[PRIX_1], soit [PRIX_1b] ; puis [PRIX_1c] et [PRIX_2]"
    assert restore(result.text, result.labels) == text


def test_what_is_not_a_price():
    for text in ("22 400 m²", "un facteur de 1,03", "DEUX POUR CENT (2 %)", "rang 3", "les deux"):
        assert find_prices(text) == []
    # The words before the parenthesis belong to the price only if they spell the same amount.
    assert mask("chacun des deux (5 000 $)").text == "chacun des deux ([PRIX_1])"


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("14 mars 2026", "2026-03-14"),
        ("1er août 2026", "2026-08-01"),
        ("quatorze mars deux mille vingt-six", "2026-03-14"),
        ("DEUX MILLE VINGT-SIX, le quatorze mars", "2026-03-14"),
        ("DEUX MILLE VINGT-SIX, le cinq fé-\nvrier", "2026-02-05"),
        ("vingt et un mars mil neuf cent quatre-vingt-\ndix-sept", "1997-03-21"),
        ("May 12, 2026", "2026-05-12"),
        ("June 1st", "????-06-01"),
        ("premier juillet", "????-07-01"),
        ("TWELFTH day of May, two thousand twenty-six", "2026-05-12"),
        ("twentieth day of the month of May, in the year two thousand twenty-six", "2026-05-20"),
        ("8 Dec 2026", "2026-12-08"),
        ("mars 2026", "2026-03-??"),
        ("2026-03-14", "2026-03-14"),
        ("14/03/2026", "2026-03-14"),
        ("03/04/2026", "03/04/2026"),  # day or month first, nobody knows
    ],
)
def test_date_masked_whole(text, value):
    result = mask(f"signé le {text}, à midi")
    assert result.text == "signé le [DATE_1], à midi"
    assert result.labels.entries["[DATE_1]"].value == value
    assert restore(result.text, result.labels) == f"signé le {text}, à midi"


def test_what_is_not_a_date():
    texts = (
        "les taxes de l'année 2026",  # a year alone stays readable
        "le loyer de mai",
        "article 12 may be amended",
        "Code civil du Québec, L.Q. 1991, c. 64",
        "article 1716 C.c.Q.",
        "dossier 2026-0412",
        "le quarante-deux mars",
    )
    for text in texts:
        assert find_dates(text) == []


def test_same_date_same_number_in_words_and_in_digits():
    text = "L'AN DEUX MILLE VINGT-SIX, le quatorze mars. Possession le 14 mars 2026 (2026-03-14)."
    result = mask(text)
    assert result.text == "L'AN [DATE_1]. Possession le [DATE_1b] ([DATE_1c])."
    assert restore(result.text, result.labels) == text
