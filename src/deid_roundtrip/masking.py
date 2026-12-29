"""Masking engine: rules, numbered labels, verification and restoration. No LLM here.

The rules detect identifiers with a fixed form (emails, phone numbers, postal codes, social
insurance numbers, GST and QST numbers, court files), prices, dates, the numbers that identify a
person (identifiers.py), and those that only their context tells apart: lot, land register
registration, minute, enterprise (NEQ), in digits or spelled out, in French or in English. Every
occurrence of a detected value is masked, and verification blocks the output if one remains.

Labels are numbered per folder, in order of appearance: [PERSONNE_1], [PERSONNE_2], [PRIX_1]. The
same value gets the same number in every document of the folder. Each way of writing a number, a
price or a date has its own label: "TROIS CENT MILLE DOLLARS (300 000 $)" is [PRIX_1], "300 000 $"
is [PRIX_1b], so the restored text is identical. A name keeps a single label, whatever its case,
but not whatever its accents. Category names stay in French because the documents are in French.

Library use:
    first = mask(text)                        # first.text, first.labels
    second = mask(other_text, first.labels)   # same folder: the numbering goes on
    restored = restore(answer, second.labels)
"""

import re
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass, field, replace
from typing import Literal, get_args

from deid_roundtrip.identifiers import find_announced, find_identifiers
from deid_roundtrip.places import QUEBEC, READABLE_PLACES, find_quebec_city, find_streets
from deid_roundtrip.prices_dates import find_dates, find_prices
from deid_roundtrip.words import (
    ACCENTS,
    CAPITALS,
    COMMON_WORDS,
    CONNECTORS,
    LINE_BREAK_HYPHEN,
    NUMBER_WORDS,
    POSSIBLE_BREAK,
    SMALL_WORDS,
    SPLIT_WORD,
    WORD,
    number_from_words,
    strip_accents,
)

Category = Literal[
    "COURRIEL",
    "TELEPHONE",
    "CODE_POSTAL",
    "NAS",
    "LOT",
    "INSCRIPTION",
    "MINUTE",
    "NEQ",
    "TAXE",
    "DOSSIER",
    "IDENTIFIANT",
    "PRIX",
    "DATE",
    # Spotted by an LLM (llm_detector), then located in the text by the code.
    "PERSONNE",
    "PROFESSIONNEL",
    "SOCIETE",
    "ADRESSE",
    "LIEU",
    "DATE_NAISSANCE",
    "NUMERO",
]
NUMERIC: set[str] = {"TELEPHONE", "NAS", "LOT", "INSCRIPTION", "MINUTE", "NEQ", "DOSSIER"}
ALPHANUMERIC: set[str] = {"CODE_POSTAL", "TAXE", "IDENTIFIANT"}
TEXTUAL: set[str] = {
    "PERSONNE", "PROFESSIONNEL", "SOCIETE", "ADRESSE", "LIEU", "DATE_NAISSANCE", "NUMERO",
}  # fmt: skip

# A shorter string cannot be searched everywhere without masking just about anything. A name can
# have two letters, "Li" or "Ng", under the conditions of `is_two_letter_name`.
MIN_STRING_LENGTH = 3

# Below 4 digits, a value ("lot 245", "minute 812") is masked only where the context points to
# it: searching for it everywhere would also mask amounts or years.
MIN_DIGITS_TO_PROPAGATE = 4
# A price is also searched without its "$", from 5 digits on: below, it would mask years.
MIN_PRICE_DIGITS_TO_PROPAGATE = 5
MIN_IDENTIFIER_LENGTH_TO_PROPAGATE = 5


@dataclass(frozen=True)
class Entity:
    start: int
    end: int
    category: Category
    # Normalized form: digits only, postal code in upper case, date as 2026-03-14, etc.
    value: str


class IncompleteMasking(Exception):
    """A detected value remains in the masked text: nothing may leave."""


class LabelConflict(Exception):
    """The text already holds something that reads like a label: restoring it would be wrong."""


# --- Labels -------------------------------------------------------------------------------

_CATEGORIES = "|".join(sorted(get_args(Category), key=len, reverse=True))
LABEL = re.compile(rf"\[(?:{_CATEGORIES})_[1-9]\d*[a-z]{{0,2}}\]")
# When restoring, a label is also recognized without its brackets: a model sometimes drops them
# ("PERSONNE_1" as a search string). So is a label whose signs are escaped, as Markdown does
# ("[PERSONNE\\_1]"): it is the same label. Only a label from the table counts. A "\\" before the
# label is an escape only if there is one before "]" too: "C:\\Users\\[PERSONNE_1]" keeps its own.
_NAME_TO_RESTORE = rf"(?:{_CATEGORIES})\\?_[1-9]\d*[a-z]{{0,2}}"
LABEL_TO_RESTORE = re.compile(
    rf"(?:\\(?=\[{_NAME_TO_RESTORE}\\\]))?\[({_NAME_TO_RESTORE})\\?\]|(?<![\w\[])({_NAME_TO_RESTORE})(?![\w\]\\])"
)


def label_in(m: re.Match) -> str:
    """The label found by LABEL_TO_RESTORE, as it stands in the table."""
    return f"[{(m.group(1) or m.group(2)).replace(chr(92), '')}]"


def group(label: str) -> str:
    """[PRIX_1] and [PRIX_1b] are two forms of PRIX_1."""
    return label.strip("[]").rstrip("abcdefghijklmnopqrstuvwxyz")


# --- Several ways to name one person

NAMES = ("PERSONNE", "PROFESSIONNEL")
TITLES = {"m.", "mr", "mr.", "mme", "mrs", "mrs.", "ms", "ms.", "me", "mtre", "monsieur", "madame"}


def is_part_of(short: str, whole: str) -> bool:
    """Is it a shorter way to write this name? "rousseau", "gilles", "g. rousseau", "rousseau g."
    for "gilles rousseau". Both are normalized; at least one word must be written in full.

    "jean roy" is not a part of "jean paul roy": a first name with a last name is a whole name, and
    a father and his son must not become one person."""
    left = whole.split()
    in_full = False
    parts = [word for word in short.split() if word not in TITLES]
    if len(left) < 2 or short == whole or len(parts) > len(left):
        return False
    if left[0] in parts and left[-1] in parts:
        return False
    for part in sorted(parts, key=lambda word: word not in left):  # whole words first
        initials = {w[0] + ".": w for w in reversed(left)}
        initials |= {"-".join(p[:1] + "." for p in w.split("-")): w for w in reversed(left)}
        if part in left:
            left.remove(part)
            long_enough = len(part) >= MIN_STRING_LENGTH
            in_full = in_full or long_enough or (len(part) == 2 and part == whole.split()[-1])
        elif part in initials:
            left.remove(initials[part])
        else:
            return False
    return in_full


def written_form(category: str, surface: str) -> str:
    """What tells two ways of writing a value apart; line breaks and kinds of space do not count.

    "Gérard PELLETIER" and "GÉRARD PELLETIER" share a label: capitals do not count in a name, an
    address or a place. But a file name or an ordinary word taken for a name must come back as it
    was: "gérard_pelletier" and "gérard pelletier" have their own label. So do "Côté" and "Cote",
    and the codes "2O1" and "201".
    """
    if category in TEXTUAL:
        lower = category in NAMES and surface == surface.lower()
        joined = re.sub(r"-\s*", "", surface)
        letters = " ".join(
            re.sub(r"[^\w\s]|_", "", joined).split()
        )  # "Jean Pierre" keeps its space
        if category != "NUMERO":  # a code, or words masked by hand
            letters = letters.lower()
        return "_" * ("_" in surface) + " " * lower + letters
    return " ".join(rejoin_split_words(surface).split())


def form_suffix(rank: int) -> str:
    """Suffix of the nth form of a value: "", "b", "c"… "z", "aa", "ab"…"""
    letters = "abcdefghijklmnopqrstuvwxyz"
    if rank < 26:
        return letters[rank] if rank else ""
    return letters[rank // 26 - 1] + letters[rank % 26]


# What looks like a label, even altered or invented by a model: "[PERSONNE 1]", "PRIX\\_1",
# "[VENDEUR_1]". Without brackets the underscore is required: "lot 12" is plain text.
LOOKS_LIKE_A_LABEL = re.compile(
    rf"\[\s*(?:{_CATEGORIES})[\s\\_-]*\d+\w*\s*\]|(?<!\w)(?:{_CATEGORIES})\\?_\d+\w*"
    r"|(?-i:\[[A-ZÀ-Ý_]+_\d+\w*\])",
    re.IGNORECASE,
)
BRACKETS = re.compile(r"\[[^\[\]\n]*\]")
# "Personne 1" in plain words: reported if the table holds [PERSONNE_1], never replaced. Not for
# the other categories: "lot 1" or "date 1" is ordinary text.
IN_PLAIN_WORDS = re.compile(
    r"(?<![\w\[])(personne|professionnel|soci[ée]t[ée]|adresse|lieu)[ \u00a0-]"
    r"(\d+[a-z]{0,2})(?!\w)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class LabelEntry:
    category: Category
    value: str
    surface: str  # original form, the one that is restored


def without_hyphens(value: str) -> str:
    """ "jean-pierre roy" and "jean pierre roy" are one person, under one number."""
    return re.sub(r"(?<=[^\W\d_])-(?=[^\W\d_])", " ", value)


@dataclass
class Labels:
    """The label table of a folder. It holds the real values: it never leaves the machine."""

    entries: dict[str, LabelEntry] = field(default_factory=dict)  # label -> what it stands for

    def __post_init__(self) -> None:
        # category, value, form, number -> label
        self._names: dict[tuple[str, str, str, str], str] = {}
        self._numbers: dict[tuple[str, str], str] = {}  # category, value -> number
        self._counts: dict[str, int] = {}
        self._people: dict[tuple[Category, str], str] = {}  # category, value -> original form
        for name, e in self.entries.items():
            number, suffix = re.search(r"_(\d+)([a-z]*)\]$", name).groups()
            self._names[e.category, e.value, written_form(e.category, e.surface), number] = name
            if not suffix:  # "[PERSONNE_1b]" can be a part of the name that holds number 1
                self._numbers[e.category, without_hyphens(e.value)] = number
            self._counts[e.category] = max(int(number), self._counts.get(e.category, 0))
            self.expect(e.category, e.value, e.surface)

    def expect(self, category: Category, value: str, surface: str) -> None:
        """Makes a name known before it gets its label: "Rousseau" can come before
        "Gilles Rousseau" in the text."""
        if category in NAMES:
            self._people.setdefault((category, value), surface)

    def _whole_name(self, category: Category, value: str) -> str | None:
        """The only person of the folder that this shorter name can stand for. None if there are
        two (a father and his daughter): the label then stays separate, nothing is guessed."""
        if category not in NAMES:
            return None
        wholes = {v for _, v in self._people if is_part_of(value, v)}
        people = [v for v in wholes if not any(is_part_of(v, other) for other in wholes)]
        return people[0] if len(people) == 1 and (category, people[0]) in self._people else None

    def add(self, category: Category, value: str, surface: str) -> str:
        """The label of this value written this way: the one it already has in the folder, or a
        new one, with the number of the value if another form of it has one. A shorter name takes
        the number of the person: "Rousseau" is [PERSONNE_1b] if "Gilles Rousseau" is [PERSONNE_1].
        """
        self.expect(category, value, surface)
        whole = self._whole_name(category, value)
        if whole and (category, without_hyphens(whole)) not in self._numbers:
            self.add(category, whole, self._people[category, whole])
        number = self._number(category, whole or value)
        key = (category, value, written_form(category, surface), number)
        name = self._names.get(key)
        if name is None:
            name = self._names[key] = self._new_name(category, number)
            self.entries[name] = LabelEntry(category, value, surface)
        elif "\n" in self.entries[name].surface and "\n" not in surface:
            self.entries[name] = LabelEntry(category, value, surface)  # without the OCR line break
        return name

    def _number(self, category: Category, value: str) -> str:
        value = without_hyphens(value)
        if (category, value) not in self._numbers:
            self._counts[category] = self._counts.get(category, 0) + 1
            self._numbers[category, value] = str(self._counts[category])
        return self._numbers[category, value]

    def _new_name(self, category: Category, number: str) -> str:
        root, rank = f"{category}_{number}", 0
        while f"[{root}{form_suffix(rank)}]" in self.entries:
            rank += 1
        return f"[{root}{form_suffix(rank)}]"


@dataclass(frozen=True)
class Masked:
    text: str
    labels: Labels  # the folder's table, completed with this document
    entities: list[Entity]  # positions in the original text


# --- Fixed forms --------------------------------------------------------------------------
# In a PDF every line ends with a real break: any of these numbers can be cut by one, never by
# a blank line.

EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}(?![\w-])")

# North American number; at least one separator between groups, so that a run of 10 digits
# (an NEQ, for instance) is not taken for a phone number.
_GAP = r"(?:[ .-]?\n| - |[ .-])"
PHONE = re.compile(
    rf"(?<![\d/-])(?:\+?1{_GAP})?(?:\(\d{{3}}\)[ \n]?|\d{{3}}(?:{_GAP}|/))\d{{3}}{_GAP}\d{{4}}"
    r"(?![\d-])"
)
# Outside North America: "+33 6 39 98 01 23", or five pairs of digits as in France.
FOREIGN_PHONE = re.compile(
    r"(?<![\w+])\+(?!1[ .(-])[1-9]\d{0,2}(?:[ .()-]{0,3}\d){6,12}(?!\d)"
    r"|(?<!\d)(?<!\d[ .-])0[1-9]([ .-])\d{2}(?:\1\d{2}){3}(?![ .-]?\d)"
)

# Letters allowed by Canada Post: never D, F, I, O, Q, U; neither W nor Z in first position.
POSTAL_CODE = re.compile(
    r"(?<![A-Za-z0-9])[ABCEGHJ-NPRSTVXY]\d[ABCEGHJ-NPRSTV-Z][ \u00a0-]?\n?\d[ABCEGHJ-NPRSTV-Z]\d"
    r"(?![A-Za-z0-9])",
    re.IGNORECASE,
)

# The same separator twice, or a line break in place of one of them.
SIN = re.compile(
    r"(?<![\d\-])(?<!\d[,.])(\d{3})(?:([ \u00a0.-]?)|-?\n)(\d{3})"
    r"(?(2)(?:\2|-?\n)|[ \u00a0.-])(\d{3})"
    r"(?!\d|[,.]\d)(?!\s?\$)"
)
# After its name, in any form: "046/454/286", or a digit in each box.
ANNOUNCED_SIN = re.compile(
    r"(?:assurance sociale|\bNAS\b|\bN\.A\.S\.|social insurance|\bSIN\b|\bS\.I\.N\.)"
    r"(?:[^.\n\d]|(?<=\bno)\.){0,40}\n?[ \t]*(\d(?:[\s./-]{0,3}\d){8})(?!\d|[,.]\d)",
    re.IGNORECASE,
)
SIN_CONTEXT = re.compile(
    r"(?:assurance sociale|\bNAS\b|social insurance|\bSIN\b)[^.\n]{0,40}$", re.IGNORECASE
)


# Registration numbers for the GST (9 digits, RT) and the QST (10 digits, TQ).
SALES_TAX = re.compile(
    r"(?<![\dA-Za-z])(?:\d{3}[ \u00a0\n]?\d{3}[ \u00a0\n]?\d{3}[ \u00a0\n]?RT"
    r"|\d{4}[ \u00a0\n]?\d{3}[ \u00a0\n]?\d{3}[ \u00a0\n]?TQ)[ \u00a0\n]?\d{4}(?![\dA-Za-z])",
    re.IGNORECASE,
)

# Quebec court file number: district, court, rank, year ("155-14-000231-265").
# OCR can add a space ("155-14-000 231-265"), and a line can end after a hyphen.
COURT_FILE = re.compile(r"(?<![\d-])\d{3}\s?-\s?\d{2}\s?-\s?\d{3}\s?\d{3}\s?-\s?\d{3}(?![\d-])")

# Date of birth, in digits or in words, after "né le", "née le", "born on"; up to the
# punctuation or the place ("à Québec"). It must hold a digit or a month: "né" requires its
# accent, so that "il ne le sait pas" is never read as a birth.
BIRTH = re.compile(
    r"(?<!\w)(?:né(?:e|es|s)?|born)\s+(?:le|on)\s+([^\W_][^,;.()\n]{2,60}?(?:,\s*\d{4})?)"
    r"(?=\s*(?:[,;.()\n]|$)|\s+(?:à|au|en|in|at)\s)",
    re.IGNORECASE,
)
# What announces a date of birth, right before a date that `find_dates` knows or before digits:
# "Date de naissance de M. Roy :", "DOB", "né à Lévis, le", "nés respectivement le".
_BIRTH_WORD = (
    r"(?:\b(?:dates? de naissance|dates? of birth|birth ?dates?|DDN|DOB)\b|\bD\.D\.N\."
    r"|\bD\.O\.B\.|(?<!lieu de )\bnaissance\s*:)"
    r"(?:[^\d.;!?]|(?<=\bM)\.|(?<=\bM[er])\.){0,50}?"
    r"|(?<!\w)(?:né(?:e|es|s|\(e\)(?:\(?s\)?)?)?|born)(?:\s+(?:respectivement|vers))?"
    # The place: after a comma, only another place, with its capital.
    r"(?:\s+(?:à|au|aux|en|in|at)\s(?:(?!\b(?:et|and|a|qui|who|died)\b|\bd[ée]c[ée]d|\bmari)"
    r"(?:[^\d.;!?,]|,(?=\s*(?-i:[A-ZÀ-Ý])))){2,50}?)?(?:,?\s+(?:le|on|en|in|the)|\s*:)?\s*:?\s*"
)
BEFORE_BIRTH = re.compile(rf"(?:{_BIRTH_WORD})$", re.IGNORECASE)
BIRTH_DIGITS = re.compile(
    rf"(?:{_BIRTH_WORD})(\d{{1,4}}([-/. ])\d{{1,2}}\2\d{{2,4}}|\d{{8}}|\d{{6}})(?![\d/-])",
    re.IGNORECASE,
)
# "nés le 3 mars 2010 et le 4 avril 2012"
BETWEEN_BIRTHS = re.compile(r"\s*(?:,|et|and)?\s*(?:le|on)?\s*", re.IGNORECASE)
MONTH = re.compile(
    r"\b(?:janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[ûu]t|septembre|octobre|novembre"
    r"|d[ée]cembre|january|february|march|april|may|june|july|august|september|october"
    r"|november|december)\b",
    re.IGNORECASE,
)


def passes_luhn(digits: str) -> bool:
    """Luhn check, which every valid social insurance number passes. After "NAS", it is not asked
    for: a number with a typing error still points to someone."""
    total = 0
    for i, c in enumerate(reversed(digits)):
        d = int(c) * (2 if i % 2 else 1)
        total += d - 9 if d > 9 else d
    return total % 10 == 0


# --- Numbers that only their context tells apart ------------------------------------------

# A number: grouped by thousands ("4 377 219", with a possible line break between two groups in
# text that comes from OCR), in one block ("1164093357") or subdivided ("245-12", old cadastre).
# Never followed by decimals ("88 412,57"); a comma followed by a space ends the number ("lots
# 4 377 219, 4 377 220"). The last guard forbids stopping before a group of thousands ("88" in
# "88 412,57").
NUMBER = re.compile(
    r"(?<![\d\-])(?<!\d[,.])"
    r"(?:\d{1,4}(?:-\d{1,4})+|\d{1,3}(?:[ \u00a0\u202f\n]\d{3})+|\d{1,3}(?:\.\d{3})+|\d{1,10})"
    r"(?![\d\-])(?!,\d)(?![ \u00a0\u202f]\d{3}(?!\d))"
)

# After the number: an amount or a measure, never an identifier.
UNIT_AFTER = re.compile(
    r"\s*(?:,\d{1,2})?\s*(?:\$|dollars?\b|€|euros?\b|%|m²|m2\b|mètres?\b|pieds?\b|ha\b|hectares?\b|acres?\b"
    r"|square\b|feet\b|metres?\b)",
    re.IGNORECASE,
)
MINUTE_AFTER = re.compile(
    r"\s*\)?\s*(?:de (?:ses|mes|leurs|son) (?:minutes|greffe)|des minutes|du greffe"
    r"|of (?:his|her|their|the) minutes|in (?:his|her|their) minutes)",
    re.IGNORECASE,
)

# In an index of immovables or a list of registrations, the number precedes the kind of deed.
DEED_AFTER = re.compile(
    r"[ \t]*(?:[—–-][ \t]*)?(?:hypoth[èe]que|vente|servitude|d[ée]cl(?:aration\b|\.)|quittance"
    r"|radiation|donation|cession|mainlev[ée]e|pr[ée]avis|hypothec|sale\b|deed\b)",
    re.IGNORECASE,
)

# Anchors: a word that directly announces the number, with at most a few linking words between.
LOT_ANCHOR = re.compile(r"\blots?\b", re.IGNORECASE)
MINUTE_ANCHOR = re.compile(r"\bminutes?\b", re.IGNORECASE)
NUMBER_ANCHOR = re.compile(
    r"\bsous (?:le|les) (?:numéros?|nos?\b\.?|n°)|\bunder (?:the )?(?:numbers?|nos?\b\.?)"
    r"|\bnuméros? d['’]inscription|\bregistration numbers?|\bNEQ\b|\benterprise numbers?",
    re.IGNORECASE,
)
# Words that say, earlier in the sentence, what "sous le numéro" refers to.
NEQ_WORD = re.compile(
    r"registre des entreprises|enterprise register|\bNEQ\b|numéro d['’]entreprise"
    r"|enterprise number",
    re.IGNORECASE,
)
REGISTRATION_WORD = re.compile(
    r"\bpubli[ée]e?s?\b|\binscrite?s?\b|\benregistr[ée]e?s?\b|publicité des droits"
    r"|registre foncier|\bregistered\b|\bpublished\b|land regist|registry office"
    r"|numéros? d['’]inscription|registration numbers?",
    re.IGNORECASE,
)
# End of a sentence: a period followed by a capital letter, or a blank line. A mere line break
# is not one: OCR cuts sentences.
SENTENCE_END = re.compile(r"[.;!?](?=\s+[A-ZÀ-Ý])|\n\s*\n")

# Words allowed between an anchor and the number it announces ("lots numéros 1 et 2").
WORDS_BETWEEN = NUMBER_WORDS | CONNECTORS | {
    "numero", "numeros", "no", "nos", "n", "number", "numbers", "ou", "or", "partie", "parties",
    "du",
}  # fmt: skip
TOKEN = re.compile(r"[^\W\d_]+|\d+|\S")


def rejoin_split_words(text: str) -> str:
    """Rejoins the words cut at the end of a line ("minu-⏎tes", "nu-⏎méro").

    Between two number words, the hyphen is kept: "SOIXANTE-⏎DIX" -> "SOIXANTE-DIX".
    """

    def rejoin(m: re.Match) -> str:
        before, after = m.group(1), m.group(2)
        if strip_accents(before) in NUMBER_WORDS and strip_accents(after) in NUMBER_WORDS:
            return f"{before}-{after}"
        return before + after

    return SPLIT_WORD.sub(rejoin, text)


def spelled_out_start(text: str, end: int) -> int:
    """Start of the spelled-out number that ends at `end` (right before "(").

    Returns `end` if there is none. "QUARANTE ET UN": the connector is taken in the middle,
    never at the head.
    """
    words = list(WORD.finditer(text, max(0, end - 400), end))
    start, limit = end, end
    i = len(words) - 1
    while i >= 0:
        m = words[i]
        if text[m.end() : limit].strip(" \t\r\n\u00a0-"):
            break  # something other than a space or a hyphen between two words
        word, word_start = strip_accents(m.group()), m.start()
        # "QUA-⏎TRE", "MIL-⏎LE": rejoin when the whole word is a number; otherwise the hyphen
        # is the real one ("SOIXANTE-⏎DIX").
        if i > 0 and LINE_BREAK_HYPHEN.fullmatch(text, words[i - 1].end(), m.start()):
            rejoined = strip_accents(words[i - 1].group()) + word
            if rejoined in NUMBER_WORDS:
                word, word_start = rejoined, words[i - 1].start()
                i -= 1
        if word not in NUMBER_WORDS and word not in CONNECTORS:
            break
        if word not in CONNECTORS:
            start = word_start
        limit = word_start
        i -= 1
    return start


def extend(text: str, start: int, end: int) -> tuple[int, int]:
    """Extends "(4 377 219)" to the spelled-out number before it, parentheses included."""
    if start == 0 or text[start - 1] != "(" or text[end : end + 1] != ")":
        return start, end
    words = spelled_out_start(text, start - 1)
    return (words, end + 1) if words < start - 1 else (start, end)


def extend_price(text: str, start: int, end: int, value: str) -> tuple[int, int]:
    """Extends "(300 000 $)" to the words before it, if they spell out the same amount."""
    words_start, words_end = extend(text, start, end)
    spelled = number_from_words(text[words_start : start - 1]) if words_start < start else None
    return (words_start, words_end) if str(spelled) == value.rstrip("€") else (start, end)


def is_tight_gap(gap: str) -> bool:
    """Between an anchor and its number: nothing but numbers, connectors, "numéro"…"""
    for token in TOKEN.findall(gap):
        if token.isdigit() or token in ",.:#()-–°":
            continue
        if strip_accents(token).rstrip(".") not in WORDS_BETWEEN:
            return False
    return True


def last_anchor(pattern: re.Pattern, left: str) -> re.Match | None:
    anchors = list(pattern.finditer(left))
    return anchors[-1] if anchors else None


def classify(text: str, start: int, end: int) -> Category | None:
    """Category of a number from its context; None if it refers to nothing known."""
    right = rejoin_split_words(text[end : end + 60])
    if UNIT_AFTER.match(right):
        return None
    if MINUTE_AFTER.match(right):
        return "MINUTE"
    if DEED_AFTER.match(right):
        return "INSCRIPTION"
    left = SENTENCE_END.split(rejoin_split_words(text[max(0, start - 250) : start]))[-1]
    candidates: list[tuple[int, Category]] = []
    for pattern, category in ((LOT_ANCHOR, "LOT"), (MINUTE_ANCHOR, "MINUTE")):
        anchor = last_anchor(pattern, left)
        if anchor and is_tight_gap(left[anchor.end() :]):
            candidates.append((anchor.end(), category))
    anchor = last_anchor(NUMBER_ANCHOR, left)
    if anchor and is_tight_gap(left[anchor.end() :]):
        # "sous le numéro" takes the meaning of the closest keyword before it.
        before = left[: anchor.end()]
        neq = last_anchor(NEQ_WORD, before)
        registration = last_anchor(REGISTRATION_WORD, before)
        if neq and (not registration or neq.end() >= registration.end()):
            candidates.append((anchor.end(), "NEQ"))
        elif registration:
            candidates.append((anchor.end(), "INSCRIPTION"))
    # The anchor closest to the number wins.
    return max(candidates)[1] if candidates else None


# --- Text strings: names, addresses -------------------------------------------------------

# A base letter stands for all its accented forms, which OCR often loses.
VARIANTS = {c: c + accented for c, accented in ACCENTS.items()}
# The characters OCR confuses with another one: "61O" for "610", "Ia" for "la".
LOOK_ALIKES = {"i": "l1", "l": "1i", "1": "li", "o": "0", "0": "o"}
# The apartment or office is part of the address, whether it follows ("300, rue X,
# appartement 12") or precedes it ("l'appartement 804 du 455, rue X").
_UNIT = r"(?:app(?:ar-?\s*tement)?\.?|apt\.?|bureau|local|suite|apartment|unit)\s+[\w-]+"
ADDRESS_SUFFIX = re.compile(r",?[ \t]*" + _UNIT, re.IGNORECASE)
# A place is searched by its name alone, so that it keeps one label: the LLM sometimes adds
# "circonscription foncière de", and "Les Îles-de-la-Madeleine" also reads "des Îles-…".
PLACE_PREFIX = re.compile(
    r"^\s*(?:(?:ville|municipalit[ée]|village|paroisse|canton|district(?:\s+judiciaire)?"
    r"|circonscription(?:\s+fonci[èe]re)?|city|registration\s+division)\s+"
    r"(?:de\s+|du\s+|des\s+|d['’]|of\s+))?(?:les?\s+)?",
    re.IGNORECASE,
)
FINAL_UNIT = re.compile(r",?[ \t]*" + _UNIT + r"\s*$", re.IGNORECASE)
UNIT_BEFORE = re.compile(_UNIT + r"(?:,?\s+(?:du|au|de\s+la|of))?,?\s*$", re.IGNORECASE)
# The LLM sometimes cuts an address at the end of a line ("22, rue⏎", "Cerisiers-⏎") or stops at
# the type of street: the street then runs to the comma that precedes the city.
UNFINISHED_ADDRESS = re.compile(
    r"(?:-\s*|\b(?:rue|avenue|av\.|boulevard|boul\.|chemin|route|rang|place|mont[ée]e|c[ôo]te"
    r"|de|des|du|la|le|l['’]|d['’])\s*)$",
    re.IGNORECASE,
)
REST_OF_STREET = re.compile(r"\s*[^\d,;()\n]{1,40}(?=,)")
# In a number, OCR reads "O" for "0" and "l" for "1" ("61O" for "610").
OCR_NUMBER = re.compile(r"\b(?=[\dol]*\d)[\dol]+\b")


def without_punctuation(string: str) -> str:
    """A string given by the LLM, without what stood around it: "Gilles Rousseau,", "« Roy »". The
    period of an abbreviation stays: "INC.", "BEAUDRY R."."""
    return re.sub(r"(?<=[^\W\d_]{5})\.$", "", string.strip(' \t\r\n,;:«»“”"'))


def normalize_text(surface: str) -> str:
    """Form that ignores case, accents, the kind of apostrophe and line breaks.

    "Camille PELLETIER" and "CAMILLE PELLETIER" thus get the same label. A hyphen at the end of a
    line is kept ("Cerisiers-⏎en-Fleurs" -> "cerisiers-en-fleurs").
    """
    rejoined = re.sub(r"-[ \t]*\r?\n[ \t]*", "-", surface).replace("’", "'").replace("_", " ")
    form = " ".join(strip_accents(rejoined).split())
    return OCR_NUMBER.sub(lambda m: m.group().translate(str.maketrans("ol", "01")), form)


def address_bounds(text: str, start: int, end: int) -> tuple[int, int]:
    """Bounds of a located address: the street completed if the LLM cut it, and the apartment."""
    if UNFINISHED_ADDRESS.search(text, start, end) or re.match(r"[ \t]*\r?\n", text[end:]):
        if rest := REST_OF_STREET.match(text, end):
            end = rest.end()
    end = whole_word(text, start, end)[1]
    if suffix := ADDRESS_SUFFIX.match(text, end):
        end = suffix.end()
    elif before := UNIT_BEFORE.search(text, max(0, start - 40), start):
        start = before.start()
    return start, end


SHARP_S = re.escape(f"[{VARIANTS['s']}]{POSSIBLE_BREAK}[{VARIANTS['s']}]")


def _spellings(word: str, look_alikes: dict[str, str]) -> str:
    pieces = []
    for i, c in enumerate(word):
        if c == "-":
            between_letters = word[i - 1 : i].isalpha() and word[i + 1 : i + 2].isalpha()
            pieces.append(r"(?:-\s*|\s+)" if between_letters else r"-\s*")  # "Jean Pierre"
        elif c == "'":
            pieces.append("['’]")
        elif c in VARIANTS or c in look_alikes:
            pieces.append(f"[{VARIANTS.get(c, c)}{look_alikes.get(c, '')}]")
        else:
            pieces.append(re.escape(c))
        if c.isalpha() and i + 1 < len(word) and word[i + 1].isalpha():
            pieces.append(POSSIBLE_BREAK)
    # "Strauß" reads "strauss" once normalized.
    return re.sub(SHARP_S, lambda m: f"(?:{m.group()}|[ßẞ])", "".join(pieces))


def _single_word(word: str) -> str:
    """The spellings of a value of one word. "Élie" is one letter away from "elle", "11" from the
    end of "ville": a look-alike only counts if the text shows that it was misread. That is a digit
    among letters ("Gi1les"), a capital I after a small letter ("GiIles"), a small l among capitals
    ("GlLLES"), or in place of the first I ("lsabelle")."""
    exact, loose = _spellings(word, {}), _spellings(word, LOOK_ALIKES)
    digits = sum(c.isdigit() for c in word)
    if exact == loose or 0 < digits < len(word) / 2:  # "Wi11iam": the value itself was misread
        return loose
    last = len(word) - 1
    character = rf"(?:[^\W_]{POSSIBLE_BREAK})"
    misread = [rf"(?={character}{{0,{last}}}\d){character}{{0,{last}}}[^\W\d_]"]
    if last:
        misread.append(rf"{character}{{0,{last - 1}}}(?-i:[a-zß-ÿ]I|l[A-ZÀ-Þ]|[A-ZÀ-Þ]{{2}}l)")
    if word[0] == "i":
        misread.append("(?-i:l)")
    return f"(?:{exact}|(?={loose})(?={'|'.join(misread)}){loose})"


def text_pattern(value: str) -> re.Pattern:
    """Any spelling of a normalized value: case, accents, apostrophes, OCR line breaks."""
    if value.isalnum():
        words = [_single_word(value)]
    else:
        words = [_spellings(word, LOOK_ALIKES) for word in value.split(" ")]
    # A digit glued to a letter is the mark of a note ("Lévis.1Jean", "OUELLET2"): it does not
    # hide the name, nor does the "_" of a file name ("Vente_ROUSSEAU_Gilles.pdf"). Two letters or
    # two digits that touch belong to the same word.
    neighbour = {True: r"\d", False: r"[^\W\d_]"}
    start = f"(?<!{neighbour[value[0].isdigit()]})" if re.match(r"\w", value) else ""
    end = f"(?!{neighbour[value[-1].isdigit()]})" if re.search(r"\w$", value) else ""
    parts, pattern = value.split(" "), words[0]
    for before, after, word in zip(parts, parts[1:], words[1:], strict=False):
        letters = before[-1:].isalpha() and after[:1].isalpha()  # "Anne Marie" is "Anne-Marie"
        pattern += (r"(?:[\s_]+|-)" if letters else r"[\s_]+") + word
    return re.compile(start + pattern + end, re.IGNORECASE)


# What follows a hyphen that the LLM took for the end of the name: "TREMBLAY-" or "TREMBLAY" for
# "TREMBLAY-⏎AUCLAIR". On the same line, only a capital goes on with the name: "Pins-Gris",
# "Sainte-Anne-de-Beaupré", but not "ouellet-2026.docx".
_CAPITALIZED = rf"[{CAPITALS}][^\W_]*"
_LINK = r"-(?:(?:de|du|des|la|le|les|sur|sous|en|et|aux?)-)*(?:[dl]['’])?"
REST_OF_WORD = re.compile(
    r"(?:(?<=-)\s*|-[ \t]*\r?\n\s*)[\w'’]+(?:-[\w'’]+)*" + rf"|(?:{_LINK}{_CAPITALIZED})+"
)
START_OF_WORD = re.compile(rf"(?<![^\W_])(?<!-)(?:{_CAPITALIZED}{_LINK})+$")


def whole_word(text: str, start: int, end: int) -> tuple[int, int]:
    """Bounds of a located name, completed if it was cut at a hyphen: "Côté" in "Roy-Côté"."""
    end = start + len(text[start:end].rstrip())
    if rest := REST_OF_WORD.match(text, end):
        end = rest.end()
    if text[start].isupper() and (before := START_OF_WORD.search(text, max(0, start - 40), start)):
        start = before.start()
    return start, end


TITLE_BEFORE = re.compile(
    r"(?<!\w)(?:m\.|mr\.?|mrs\.?|ms\.?|mme|mmes|me|mtre|monsieur|madame|famille|époux)\s+$",
    re.IGNORECASE,
)


def is_ordinary_word(text: str, value: str, start: int) -> bool:
    """Is this occurrence of a name the ordinary word, "à côté" for Mr. Côté?"""
    if value not in COMMON_WORDS or not text[start].islower():
        return False
    return not TITLE_BEFORE.search(text, max(0, start - 12), start)


def is_two_letter_name(text: str, value: str, m: re.Match) -> bool:
    """Mrs. Li, not the unit "li" nor the lot L1. Mr. Le, but not "Le prix": a name that is also a
    small word counts only after a title."""
    if not m.group().isalpha() or not m.group()[0].isupper():
        return False
    return value not in SMALL_WORDS or bool(
        TITLE_BEFORE.search(text, max(0, m.start() - 12), m.start())
    )


def two_letters(category: str, value: str) -> bool:
    return category in NAMES and len(value) == 2 and value.isalpha()


def occurrences_of(text: str, string: str, pattern: re.Pattern) -> list[re.Match]:
    """Occurrences of a name, without the ordinary words that look like it. A name given in lower
    case, or that has no other occurrence, is searched everywhere: in doubt, mask."""
    found = list(pattern.finditer(text))
    if string.strip()[:1].islower():
        return found
    value = normalize_text(string)
    return [m for m in found if not is_ordinary_word(text, value, m.start())] or found


# --- Detection ----------------------------------------------------------------------------


def normalize(category: str, surface: str) -> str:
    if category in NUMERIC:
        digits = re.sub(r"\D", "", surface.rsplit("(", 1)[-1])
        if category == "TELEPHONE" and len(digits) == 11:
            digits = digits.removeprefix("1")
        return digits
    if category in ALPHANUMERIC:
        return re.sub(r"[\s-]", "", surface).upper()
    if category in TEXTUAL:
        return normalize_text(surface)
    return surface.casefold()


def occurrence_pattern(category: str, value: str) -> re.Pattern:
    """Any spelling of the value: "4 377 219", "4377219", "g6p 0z3"…"""
    if category in NUMERIC:
        separator = (
            r"(?: - |[\s()./\-]{0,2})" if category == "TELEPHONE" else r"[ \u00a0\u202f\n.\-]?"
        )
        body = separator.join(value)
        if category == "TELEPHONE":
            body = rf"(?:\+?1{separator}|\+)?{body}"
        if category == "NAS":
            body = r"[\s./\-]{0,3}".join(value)
        # Whole number: no adjacent digit, no neighbouring group of thousands, no decimals.
        return re.compile(rf"(?<!\d)(?<!\d[ \u00a0\u202f]){body}(?![ \u00a0\u202f]?\d)(?![,.]\d)")
    if category == "PRIX":
        whole, _, cents = value.rstrip("€").partition(".")
        body = "[ ,\u00a0\u202f\n]?".join(whole)
        decimals = rf"[.,]{cents.ljust(2, '0')}" if cents else r"(?:[.,]00?)?"
        return re.compile(
            rf"(?<!\d)(?<!\d[ .,\u00a0\u202f]){body}{decimals}(?![ \u00a0\u202f]?\d)(?![,.]\d)"
        )
    if category in ALPHANUMERIC:
        body = "[ \u00a0\n-]?".join(re.escape(c) for c in value)
        return re.compile(rf"(?<![A-Za-z0-9]){body}(?![A-Za-z0-9])", re.IGNORECASE)
    if category in TEXTUAL:
        return text_pattern(value)
    return re.compile(rf"(?<![\w.+-]){re.escape(value)}(?![\w-])", re.IGNORECASE)


def find_births(text: str, dates: list[tuple[int, int, str]]) -> list[tuple[int, int]]:
    """The dates of birth, among the dates already found or in a form of their own."""
    births: list[tuple[int, int]] = []
    for start, end, _ in sorted(dates):
        announced = BEFORE_BIRTH.search(text, max(0, start - 120), start)
        if announced or any(BETWEEN_BIRTHS.fullmatch(text, e, start) for _, e in births):
            births.append((start, end))
    births += [m.span(1) for m in BIRTH_DIGITS.finditer(text)]
    for m in BIRTH.finditer(text):
        inside = {start for start, end, _ in dates if m.start(1) <= start and end <= m.end(1)}
        # Two dates: a birth and a death, or two births. They were told apart above.
        alone = all(start <= m.start(1) for start in inside)
        if alone and (re.search(r"\d", m.group(1)) or MONTH.search(m.group(1))):
            births.append(m.span(1))
    return births


def _direct_candidates(text: str) -> list[Entity]:
    found: list[Entity] = []

    def add(start: int, end: int, category: Category) -> None:
        found.append(Entity(start, end, category, normalize(category, text[start:end])))

    for m in EMAIL.finditer(text):
        add(m.start(), m.end(), "COURRIEL")
    for pattern in (PHONE, FOREIGN_PHONE):
        for m in pattern.finditer(text):
            add(m.start(), m.end(), "TELEPHONE")
    for m in POSTAL_CODE.finditer(text):
        add(m.start(), m.end(), "CODE_POSTAL")
    for m in SALES_TAX.finditer(text):
        add(m.start(), m.end(), "TAXE")
    for m in COURT_FILE.finditer(text):
        add(m.start(), m.end(), "DOSSIER")
    dates = find_dates(text)
    births = find_births(text, dates)
    for start, end in births:
        add(start, end, "DATE_NAISSANCE")
    # The same day written otherwise: a plain date can be shown, a date of birth never.
    days = {value for start, end, value in dates if (start, end) in births and "?" not in value}
    for start, end, value in dates:  # after births, which win at the same place
        if value in days:
            add(start, end, "DATE_NAISSANCE")
        else:
            found.append(Entity(start, end, "DATE", value))
    for start, end, value in find_prices(text):
        found.append(Entity(*extend_price(text, start, end, value), "PRIX", value))
    for start, end, value in find_quebec_city(text):
        found.append(Entity(start, end, "LIEU", value))
    for start, end in find_streets(text):
        add(start, end, "LIEU")
    for m in SIN.finditer(text):
        digits = m.group(1) + m.group(3) + m.group(4)
        context = SIN_CONTEXT.search(text[max(0, m.start() - 60) : m.start()])
        if context or (m.group(2) and passes_luhn(digits)):
            add(m.start(), m.end(), "NAS")
    for m in ANNOUNCED_SIN.finditer(text):
        add(m.start(1), m.end(1), "NAS")
    for m in NUMBER.finditer(text):
        start, end = extend(text, m.start(), m.end())
        category = classify(text, start, end)
        if category:
            add(start, end, category)
    for start, end in find_identifiers(text):
        add(start, end, "IDENTIFIANT")
    for start, end in find_announced(text, [(e.start, e.end) for e in found]):
        if not UNIT_AFTER.match(text[end : end + 60]):  # "le terrain compte 12 500 pieds carrés"
            add(start, end, "IDENTIFIANT")
    return found


def can_be_searched(category: str, value: str) -> bool:
    """Can the value be searched everywhere without masking just about anything?"""
    if category == "DATE" or (category, value) == ("LIEU", QUEBEC):
        return False  # each spelling of a date is detected on its own; Québec is also a province
    if category == "PRIX":
        return len(value.rstrip("€").partition(".")[0]) >= MIN_PRICE_DIGITS_TO_PROPAGATE
    if category == "IDENTIFIANT":
        return len(value) >= MIN_IDENTIFIER_LENGTH_TO_PROPAGATE  # "815", "4821": anything
    return category not in NUMERIC or len(value) >= MIN_DIGITS_TO_PROPAGATE


def _propagate(text: str, direct: list[Entity]) -> list[Entity]:
    """Every other occurrence of the detected values, with the same category."""
    values = {(e.category, e.value) for e in direct}
    found = []
    for category, value in sorted(values):
        if not can_be_searched(category, value):
            continue
        for m in occurrence_pattern(category, value).finditer(text):
            if category == "PRIX":
                start, end = extend_price(text, m.start(), m.end(), value)
            else:
                start, end = extend(text, m.start(), m.end())
            found.append(Entity(start, end, category, value))
    return found


def _without_overlap(text: str, entities: list[Entity]) -> list[Entity]:
    """Keeps, among overlapping entities, the first one, then the longest. Two that overlap in part
    become one, so that no end stays readable: "Gilles ROUSSEAU" and "ROUSSEAU ET FILS INC."."""
    kept: list[Entity] = []
    for e in sorted(entities, key=lambda e: (e.start, -(e.end - e.start))):
        if not kept or e.start >= kept[-1].end:
            kept.append(e)
        elif e.end > kept[-1].end:
            pair = sorted((kept[-1], e), key=lambda e: e.start - e.end)  # the longest first
            category = next((p.category for p in pair if p.category in TEXTUAL), "NUMERO")
            whole = normalize_text(text[kept[-1].start : e.end])
            kept[-1] = Entity(kept[-1].start, e.end, category, whole)
    return kept


def detect(text: str) -> list[Entity]:
    """Entities detected by the rules, sorted and without overlap."""
    direct = _direct_candidates(text)
    # At the same position, a direct detection comes before a propagated one.
    return _without_overlap(text, direct + _propagate(text, direct))


# Civic number at the head of an address: "2045, ", "4512 ", "2045 et 2047, ".
CIVIC_NUMBERS = r"(?<!\w)\d+[a-z]?(?:\s*(?:,|et|à|and|&|-)\s*\d+[a-z]?)*,?\s+"


def other_numbers_same_street(text: str, value: str) -> list[Entity]:
    """The street of an address, preceded by other civic numbers ("portant les numéros 2045 et
    2047, boulevard des Chênes-Verts" when the LLM only gave "2045, boulevard…")."""
    m = re.match(r"\d+[a-z]?,?\s+(\D.*)", value)
    if not m:
        return []
    street = text_pattern(m.group(1)).pattern.removeprefix(r"(?<!\w)")
    found = []
    for occurrence in re.finditer(CIVIC_NUMBERS + street, text, re.IGNORECASE):
        start, end = address_bounds(text, *occurrence.span())
        found.append(Entity(start, end, "ADRESSE", normalize_text(text[start:end])))
    return found


def entities_from_strings(
    text: str, strings: list[tuple[Category, str]]
) -> tuple[list[Entity], list[tuple[str, str]]]:
    """Locates in the text every string given by an LLM, with all its occurrences.

    The LLM never gives positions: the code looks for them. Also returns the strings that mask
    nothing: not found, too short, or a place that stays readable.
    """
    entities: list[Entity] = []
    rejected: list[tuple[str, str]] = []
    for category, string in strings:
        # An address is searched without its apartment, then attached to each occurrence: the
        # description of the immovable often writes the same address differently.
        searched = FINAL_UNIT.sub("", string) if category == "ADRESSE" else string
        if category == "LIEU":
            searched = PLACE_PREFIX.sub("", string)
        value = normalize(category, searched)
        found = []
        readable = category == "LIEU" and value in READABLE_PLACES
        pattern, occurrences = occurrence_pattern(category, value), []
        if two_letters(category, value):
            occurrences = [m for m in pattern.finditer(text) if is_two_letter_name(text, value, m)]
        elif len(value.replace(" ", "")) >= MIN_STRING_LENGTH and not readable:
            occurrences = occurrences_of(text, searched, pattern)
        if occurrences:
            for m in occurrences:
                if category == "ADRESSE":
                    # The value follows the completed address: the label must restore all of it.
                    start, end = address_bounds(text, *m.span())
                    entity = Entity(start, end, category, normalize_text(text[start:end]))
                elif category in TEXTUAL:
                    start, end = whole_word(text, *m.span())
                    entity = Entity(start, end, category, normalize_text(text[start:end]))
                else:
                    entity = Entity(m.start(), m.end(), category, value)
                found.append(entity)
            if category == "ADRESSE" and found:
                found += other_numbers_same_street(text, found[0].value)
        if not found:
            rejected.append((category, string))
        entities += found
    # Same occurrence found twice: the longest one stays, then the first one found.
    return _without_overlap(text, entities), rejected


def combine(text: str, *lists: list[Entity]) -> list[Entity]:
    """Merges several detections; at the same place, the first list wins."""
    return _without_overlap(text, [e for entities in lists for e in entities])


# --- Masking, verification, restoration ---------------------------------------------------


def verify(masked_text: str, entities: list[Entity]) -> None:
    """Raises IncompleteMasking if a detected value remains, in any spelling."""
    without_labels = LABEL.sub("[]", masked_text)
    for e in entities:
        if not can_be_searched(e.category, e.value):
            continue
        for m in occurrence_pattern(e.category, e.value).finditer(without_labels):
            if e.category in TEXTUAL and is_ordinary_word(without_labels, e.value, m.start()):
                continue
            if two_letters(e.category, e.value) and not is_two_letter_name(
                without_labels, e.value, m
            ):
                continue
            raise IncompleteMasking(f"a value of category {e.category} remains")
    detected = {(e.category, e.value) for e in entities}
    for category, finds in (
        ("PRIX", find_prices),
        ("DATE", find_dates),
        ("LIEU", find_quebec_city),
    ):
        if any((category, value) in detected for _, _, value in finds(without_labels)):
            raise IncompleteMasking(f"a value of category {category} remains")
    # A spelled-out number left before "[LOT_…]" or "([LOT_…])" would give the value away.
    for m in LABEL.finditer(masked_text):
        if not m.group().startswith(("[LOT_", "[INSCRIPTION_", "[MINUTE_", "[NEQ_", "[DOSSIER_")):
            continue
        end = m.start() - 1 if masked_text[m.start() - 1 : m.start()] == "(" else m.start()
        if spelled_out_start(masked_text, end) < end:
            raise IncompleteMasking("a spelled-out number remains before a label")


def remembered(text: str, labels: Labels, mistakes: Collection[str] = ()) -> list[Entity]:
    """Values that the folder already knows, wherever they stand in a new document.

    Prices and dates are left to the rules: they do not identify anyone. A name of one word needs
    its capital letter, so that Mr. Côté does not mask "à côté". `mistakes` are labels: what they
    stand for is no longer looked for.
    """
    wrong = {(e.category, e.value) for n, e in labels.entries.items() if n in mistakes}
    found = []
    for category, value in dict.fromkeys((e.category, e.value) for e in labels.entries.values()):
        short_name = two_letters(category, value)
        too_short = len(value.replace(" ", "")) < MIN_STRING_LENGTH and not short_name
        if (category, value) in wrong:
            continue
        if category in ("PRIX", "DATE") or too_short or not can_be_searched(category, value):
            continue
        for m in occurrence_pattern(category, value).finditer(text):
            if short_name and not is_two_letter_name(text, value, m):
                continue
            if category not in TEXTUAL:
                found.append(Entity(*extend(text, *m.span()), category, value))
            elif " " in value or not m.group()[0].islower():
                start, end = whole_word(text, *m.span())
                found.append(Entity(start, end, category, normalize_text(text[start:end])))
    return _without_overlap(text, found)


def mask(
    text: str,
    labels: Labels | None = None,
    detector: Callable[[str], list[Entity]] = detect,
    mistakes: Collection[str] = (),
) -> Masked:
    """Masks the text with the folder's labels; `detector` defaults to the rules alone.

    The table received is left as it is: the completed one is in the result, so a masking that
    fails changes nothing.
    """
    if conflict := LABEL_TO_RESTORE.search(text):
        raise LabelConflict(f"the text already contains {conflict.group()}")
    labels = labels or Labels()
    detected = detector(text)
    known = remembered(text, labels, mistakes)
    return _replace(text, labels, detected, combine(text, detected, known))


def mask_question(
    text: str,
    labels: Labels,
    detected: list[Entity],
    by_hand: Sequence[tuple[Category, str]] = (),
    readable: Collection[tuple[Category, str]] = (),
    mistakes: Collection[str] = (),
) -> Masked:
    """Masks what a person types for the AI.

    Unlike a document, it can already hold labels of the folder: "Qui est [PERSONNE_1] ?". The
    values of `readable` (category, value) stay as they are: the copy shows them too.
    """
    taken = []
    for m in LABEL_TO_RESTORE.finditer(text):
        if label_in(m) not in labels.entries:
            raise LabelConflict(f"no label {label_in(m)} in this folder")
        taken.append(m.span())

    def outside(entities: list[Entity]) -> list[Entity]:
        return [e for e in entities if not any(s < e.end and e.start < end for s, end in taken)]

    def stays_readable(e: Entity) -> bool:
        """The value itself, or "Rousseau" inside "Gilles Rousseau"."""
        inside = e.category in TEXTUAL and any(
            category in TEXTUAL and is_part_of(e.value, value) for category, value in readable
        )
        return (e.category, e.value) in readable or inside

    detected = outside(detected)
    found = combine(text, detected, outside(remembered(text, labels, mistakes)))
    entities = [e for e in found if (e.category, e.value) not in readable]
    checked = [e for e in detected if not stays_readable(e)]
    masked = _replace(text, labels, checked, entities)
    in_brackets = LABEL_TO_RESTORE.sub(label_in, masked.text)  # typed as PERSONNE_1
    masked = replace(masked, text=in_brackets)
    for category, passage in by_hand:
        masked = mask_passage(masked.text, masked.labels, category, passage)
    return masked


def _replace(text: str, labels: Labels, detected: list[Entity], entities: list[Entity]) -> Masked:
    labels = Labels(dict(labels.entries))
    for e in entities:
        labels.expect(e.category, e.value, text[e.start : e.end])
    pieces, position = [], 0
    for e in entities:
        name = labels.add(e.category, e.value, text[e.start : e.end])
        pieces += [text[position : e.start], name]
        position = e.end
    pieces.append(text[position:])
    result = "".join(pieces)
    verify(result, detected)
    return Masked(result, labels, entities)


def restore(text: str, labels: Labels) -> str:
    """Puts the original values back; a label absent from the table stays as it is."""

    def original(m: re.Match) -> str:
        entry = labels.entries.get(label_in(m))
        return entry.surface if entry else m.group()

    return LABEL_TO_RESTORE.sub(original, text)


def restorable(text: str, labels: Labels) -> tuple[int, list[str]]:
    """How many labels `restore` replaces, and what looks like a label but stays as it is."""
    known = [m.span() for m in LABEL_TO_RESTORE.finditer(text) if label_in(m) in labels.entries]
    brackets = {m.span(): m.group() for m in BRACKETS.finditer(text)}

    def in_full(m: re.Match) -> str:
        """The whole brackets, when a model wrote more than the label: "[PRIX_1 en lettres]"."""
        around = (b for (s, e), b in brackets.items() if s <= m.start() and m.end() <= e)
        return next(around, m.group())

    left = [
        in_full(m)
        for m in LOOKS_LIKE_A_LABEL.finditer(text)
        if not any(s < m.end() and m.start() < e for s, e in known)
    ]
    left += [
        m.group()
        for m in IN_PLAIN_WORDS.finditer(text)
        if f"[{strip_accents(m.group(1)).upper()}_{m.group(2).lower()}]" in labels.entries
    ]
    return len(known), list(dict.fromkeys(left))


# --- Corrections by the reader ------------------------------------------------------------


def canonical_value(category: Category, passage: str) -> str:
    """Value of a passage given by hand: the one the rules would give it, so the same label."""
    if category in ("PRIX", "DATE"):
        finds = find_prices(passage) if category == "PRIX" else find_dates(passage)
        whole = [v for start, end, v in finds if passage[start:end].strip() == passage.strip()]
        return whole[0] if whole else normalize_text(passage)
    return normalize(category, passage) or normalize_text(passage)


def without_line_break(text: str, passage: str) -> str:
    """ "DU-⏎BOIS" is "DUBOIS" if the text also holds it in one piece: both are then masked.
    Otherwise the hyphen may belong to the name ("Pins-⏎Gris"), and the passage does not change."""
    joined = LINE_BREAK_HYPHEN.sub("", passage)
    if joined == passage or not joined.strip():
        return passage
    found = text_pattern(normalize_text(joined)).finditer(text)
    return joined if any(not LINE_BREAK_HYPHEN.search(m.group()) for m in found) else passage


def mask_passage(text: str, labels: Labels, category: Category, passage: str) -> Masked:
    """Masks every occurrence of a passage the tool missed, whatever its case and line breaks."""
    if LABEL_TO_RESTORE.search(passage):
        raise LabelConflict("the passage contains a label")
    passage = without_line_break(text, passage)
    value = canonical_value(category, passage)
    labels = Labels(dict(labels.entries))
    taken = [m.span() for m in LABEL.finditer(text)]
    pieces, position, entities = [], 0, []
    pattern = text_pattern(normalize_text(passage)) if passage.strip() else None
    for m in occurrences_of(text, passage, pattern) if pattern else ():
        start, end = m.start(), m.start() + len(m.group().rstrip())
        if any(s < end and start < e for s, e in taken):
            continue
        entities.append(Entity(start, end, category, value))
        pieces += [text[position:start], labels.add(category, value, text[start:end])]
        position = end
    return Masked("".join([*pieces, text[position:]]), labels, entities)


def mask_again(masked: Masked, by_hand: Collection[str]) -> Masked:
    """The labels that a person had put in an earlier copy of this document, put back."""
    entries = [masked.labels.entries[n] for n in by_hand if n in masked.labels.entries]
    text, labels = masked.text, masked.labels
    # The longest first, as for `Review.hide`: "11" can also be inside "11, rue des Pins".
    for entry in sorted(entries, key=lambda e: len(e.surface), reverse=True):
        result = mask_passage(text, labels, entry.category, entry.surface)
        text, labels = result.text, result.labels
    return replace(masked, text=text, labels=labels)


def reveal(text: str, labels: Labels, name: str) -> tuple[str, int]:
    """Puts back one value, in all its forms: [PRIX_1] and [PRIX_1b] show the same amount."""
    shown = labels.entries[name]
    count = 0

    def original(m: re.Match) -> str:
        nonlocal count
        entry = labels.entries.get(m.group())
        if entry is None or (entry.category, entry.value) != (shown.category, shown.value):
            return m.group()
        count += 1
        return entry.surface

    return LABEL.sub(original, text), count
