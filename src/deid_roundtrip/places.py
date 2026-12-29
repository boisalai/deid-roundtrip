"""Two kinds of places that do not depend on the LLM: the city of Québec, and French street names
without a civic number. The LLM spots all the others.

For "Québec" the LLM cannot help: it returns a string, and the same string names the city, which is
masked, and the province, the cadastre or a statute, which stay readable. Only the context tells.
"""

import re

from deid_roundtrip.words import CAPITALS, any_word

Find = tuple[int, int, str]

QUEBEC = "quebec"
# Never masked on the word of the LLM: "Québec" depends on its context, "Canada" singles out nobody.
READABLE_PLACES = {QUEBEC, "canada"}

_QUEBEC = any_word([QUEBEC], {"e": "[eé]"})
# "à Québec", "Ville de Québec", "circonscription foncière de Québec", "City of Québec".
_BEFORE = (
    r"(?:\b(?:à|at)|\b(?:ville|district|judiciaire|justice|fonci[èe]re|fonc\.|r[ée]gion"
    r"|m[ée]tropolitaine|agglom[ée]ration)\s+de|\b(?:city|district|division)\s+of)\s+"
)
# "Québec (Québec)", or a postal code of the city, which starts with G1, G2 or G3. Another code
# follows the province: "Lévis, Québec G6V 0Z1".
_AFTER = r"\s*\(Q|,?\s+G[1-3][A-Z]"
QUEBEC_CITY = re.compile(
    rf"{_BEFORE}(?P<after_word>{_QUEBEC})|(?P<before_word>{_QUEBEC})(?={_AFTER})", re.IGNORECASE
)


# "rue des Goélands", "chemin du Rang-Trois": the type of street, then a capitalized name.
_CAPITALIZED = rf"(?-i:[{CAPITALS}])[^\W\d_]*(?:['’-]\s*[^\W\d_]+)*"
STREET = re.compile(
    r"\b(?:rue|avenue|boulevard|chemin|route|rang|mont[ée]e|ruelle|all[ée]e)\s+"
    rf"(?:(?:de\s+la|de\s+l['’]|du|des|de|d['’]|la|le|l['’])\s*)?{_CAPITALIZED}"
    rf"(?:[ ]{_CAPITALIZED}){{0,2}}",
    re.IGNORECASE,
)
CIVIC_NUMBER_BEFORE = re.compile(r"\d[a-z]?,?\s*$", re.IGNORECASE)


def find_streets(text: str) -> list[tuple[int, int]]:
    """Streets without a civic number; with one, it is an address, left to the LLM."""
    return [
        m.span()
        for m in STREET.finditer(text)
        if not CIVIC_NUMBER_BEFORE.search(text, max(0, m.start() - 12), m.start())
    ]


def find_quebec_city(text: str) -> list[Find]:
    return [(*m.span(m.lastgroup), QUEBEC) for m in QUEBEC_CITY.finditer(text)]
