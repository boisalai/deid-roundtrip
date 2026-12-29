"""Prices and dates, in digits or spelled out, in French or in English. Rules only.

Each find returns (start, end, value). The value does not depend on the spelling: "14 mars 2026"
and "quatorze mars deux mille vingt-six" are both 2026-03-14, so they get the same label.

A year alone ("pour l'année 2026") or a month alone is not a date here: it stays readable.
"""

import re
from decimal import Decimal

from deid_roundtrip.words import (
    GAP,
    ORDINAL_VALUES,
    SPELLED_NUMBER,
    any_word,
    number_from_words,
    strip_accents,
)

Find = tuple[int, int, str]

# --- Prices -------------------------------------------------------------------------------

_SPACE = "[ \u00a0\u202f]"
# "345 000,00" (a line break is possible between two groups), "345,000.00", "345000".
_DIGITS = (
    r"(?:\d{1,3}(?:[ \u00a0\u202f\n]\d{3})+(?:[.,]\d{1,2})?(?!\d)"
    r"|\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?(?!\d)|\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?(?!\d)|\d+(?:[.,]\d{1,2})?(?!\d))"
)
_SCALE = (
    rf"(?:{_SPACE}?(?:(?-i:[kKM])|millions?|milliards?|billions?|thousand)\b(?:{_SPACE}de\b)?)?"
)
_BEFORE = (
    rf"(?<!\d)(?<!\d{_SPACE})(?:(?:\b(?:CAD?|USD?){_SPACE}?)?\\?\$|€){_SPACE}?{_DIGITS}{_SCALE}"
)
_AFTER = (
    rf"(?<![\d$€])(?<!\d[.,])(?<![$€]{_SPACE}){_DIGITS}{_SCALE}"
    rf"\s?(?:\\?\$(?:{_SPACE}?CAD?\b)?|dollars?\b|CAD\b|€|euros?\b|EUR\b)"
)
AMOUNT = re.compile(rf"{_BEFORE}|{_AFTER}", re.IGNORECASE)
# "TROIS CENT MILLE DOLLARS (300 000,00 $)", "cent dollars et cinquante cents".
SPELLED_AMOUNT = re.compile(
    rf"(?P<words>{SPELLED_NUMBER})\s+(?:de\s+)?{any_word(['dollar', 'dollars', 'euro', 'euros'])}"
    rf"(?:\s+(?:canadiens|canadian))?(?:\s+(?:et|and)\s+(?P<cents>{SPELLED_NUMBER})(?<=cents))?"
    rf"(?:\s*\(\s*(?P<digits>{_BEFORE}|{_AFTER})\s*\))?",
    re.IGNORECASE,
)
EURO = re.compile(r"€|\beur(?:os?)?\b", re.IGNORECASE)
_SCALES = {"k": 10**3, "t": 10**3, "m": 10**6, "b": 10**9}


def amount_value(surface: str) -> str:
    """Canonical value of an amount in digits: "345 000,00 $" and "$345,000" -> "345000". Euros keep
    their sign ("345000€"): it is not the same price."""
    m = re.search(rf"({_DIGITS})({_SCALE})", surface, re.IGNORECASE)
    number = re.fullmatch(r"([\d.,]*?)(?:[.,](\d{1,2}))?", re.sub(r"\s", "", m.group(1)))
    whole = re.sub(r"\D", "", number.group(1))
    value = Decimal(f"{whole}.{number.group(2) or 0}")
    scale = m.group(2).strip().casefold()
    if scale:
        value *= 10**9 if scale.startswith("milliard") else _SCALES[scale[0]]
    return f"{value.normalize():f}" + "€" * bool(EURO.search(surface))


def find_prices(text: str) -> list[Find]:
    finds = []
    for m in SPELLED_AMOUNT.finditer(text):
        if m.group("digits"):
            value = amount_value(m.group("digits"))
        else:
            euros = "€" * bool(EURO.search(m.group()))
            value = str(number_from_words(m.group("words")))
            if m.group("cents"):
                cents = number_from_words(re.sub(r"\W+\w+$", "", m.group("cents")))
                value = f"{(Decimal(value) + Decimal(cents or 0) / 100).normalize():f}"
            value += euros
        finds.append((m.start(), m.end(), value))
    finds += [(m.start(), m.end(), amount_value(m.group())) for m in AMOUNT.finditer(text)]
    return finds


# --- Dates --------------------------------------------------------------------------------

_FRENCH = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre",
           "octobre", "novembre", "decembre"]  # fmt: skip
_ENGLISH = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
            "october", "november", "december"]  # fmt: skip
_SHORT = {
    "janv": 1, "jan": 1, "fevr": 2, "feb": 2, "mar": 3, "avr": 4, "apr": 4, "jun": 6, "juil": 7,
    "juill": 7, "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}  # fmt: skip
MONTH_NUMBERS = {w: i + 1 for names in (_FRENCH, _ENGLISH) for i, w in enumerate(names)} | _SHORT
_ACCENTS = {"e": "[eé]", "u": "[uû]"}
# English months keep their capital, so that "article 12 may be amended" is not a date.
_CAPITALIZED = [form for w in _ENGLISH for form in (w.capitalize(), w.upper())]
_MONTH = rf"(?:{any_word(_FRENCH, _ACCENTS)}|(?-i:{any_word(_CAPITALIZED)}))"
_SHORT_MONTH = rf"(?:{any_word(_SHORT, _ACCENTS)}\.?)"
_ORDINAL = rf"(?:(?:twenty|thirty){GAP})?{any_word(ORDINAL_VALUES)}"
_DAY = rf"(?:(?<![\d.,])\d{{1,2}}(?:er|st|nd|rd|th)?|{_ORDINAL}|{SPELLED_NUMBER})"
_YEAR = rf"(?:\d{{4}}(?!\d)|{SPELLED_NUMBER})"

DAY_FIRST = re.compile(
    rf"(?P<day>{_DAY})\s+(?:day\s+)?(?:of\s+(?:the\s+month\s+of\s+)?)?"
    rf"(?P<month>{_MONTH}|{_SHORT_MONTH})",
    re.IGNORECASE,
)
MONTH_FIRST = re.compile(
    rf"(?P<month>(?-i:{any_word(_CAPITALIZED)})|{_SHORT_MONTH})\s+"
    r"(?P<day>\d{1,2})(?:st|nd|rd|th)?(?!\d|[.,]\d)",
    re.IGNORECASE,
)
MONTH_ALONE = re.compile(rf"(?P<month>{_MONTH})", re.IGNORECASE)
YEAR_AFTER = re.compile(
    rf",?\s+(?:(?:in|of)\s+the\s+year\s+|of\s+|de\s+l['’]an(?:née)?\s+)?(?P<year>{_YEAR})",
    re.IGNORECASE,
)
# "L'AN DEUX MILLE VINGT-SIX, le quatorze mars".
YEAR_BEFORE = re.compile(rf"(?P<year>{_YEAR}),?\s+le\s+$", re.IGNORECASE)
YEAR_MONTH_DAY = re.compile(
    r"(?<![\d/.-])(\d{4})([-/.])(0?[1-9]|1[0-2])\2(0?[1-9]|[12]\d|3[01])(?!\d|[/.-]\d)"
)
DAY_MONTH_YEAR = re.compile(r"(?<![\d/.-])(\d{1,2})([-/.])(\d{1,2})\2(\d{4})(?!\d|[/.-]\d)")


def _number(surface: str) -> int | None:
    digits = re.match(r"\d+", surface)
    return int(digits.group()) if digits else number_from_words(surface)


def _is_year(year: int | None) -> bool:
    return year is not None and 1600 <= year < 2200


def _date(year: int | None, month: int, day: int | None) -> str:
    return f"{year or '????'}-{month:02}-{f'{day:02}' if day else '??'}"


def _month_number(surface: str) -> int:
    return MONTH_NUMBERS["".join(c for c in strip_accents(surface) if c.isalpha())]


def _with_year(text: str, start: int, end: int) -> tuple[int, int, int | None]:
    """Extends a day and month to their year, written after or, in a deed's heading, before."""
    after = YEAR_AFTER.match(text, end)
    if after and _is_year(year := _number(after.group("year"))):
        return start, after.end(), year
    left = max(0, start - 200)
    before = YEAR_BEFORE.search(text[left:start])
    if before and _is_year(year := _number(before.group("year"))):
        return left + before.start(), end, year
    return start, end, None


def find_dates(text: str) -> list[Find]:
    finds = []
    for pattern in (DAY_FIRST, MONTH_FIRST):
        for m in pattern.finditer(text):
            day, month = _number(m.group("day")), _month_number(m.group("month"))
            if not day or day > 31:
                continue
            start, end, year = _with_year(text, *m.span())
            shortened = strip_accents(m.group("month")).rstrip(".") in _SHORT
            if year or not shortened:  # "3 oct" alone is too vague
                finds.append((start, end, _date(year, month, day)))
    for m in MONTH_ALONE.finditer(text):
        after = YEAR_AFTER.match(text, m.end())
        if after and _is_year(year := _number(after.group("year"))):
            finds.append((m.start(), after.end(), _date(year, _month_number(m.group()), None)))
    for m in YEAR_MONTH_DAY.finditer(text):
        if _is_year(int(m.group(1))):
            value = _date(int(m.group(1)), int(m.group(3)), int(m.group(4)))
            finds.append((m.start(), m.end(), value))
    for m in DAY_MONTH_YEAR.finditer(text):
        first, second, year = int(m.group(1)), int(m.group(3)), int(m.group(4))
        if not _is_year(year) or not 1 <= min(first, second) <= 12 or max(first, second) > 31:
            continue
        if min(first, second) == max(first, second) or max(first, second) > 12:
            value = _date(year, min(first, second), max(first, second))
        else:
            value = m.group()  # "03/04/2026": day or month first, nobody knows
        finds.append((m.start(), m.end(), value))
    return finds
