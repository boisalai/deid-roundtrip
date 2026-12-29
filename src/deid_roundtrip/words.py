"""Words cut by OCR and numbers spelled out, in French and in English."""

import html
import re
import unicodedata

NUMBER_VALUES = {
    # French, without accents
    "zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6,
    "sept": 7, "huit": 8, "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13,
    "quatorze": 14, "quinze": 15, "seize": 16, "vingt": 20, "vingts": 20, "trente": 30,
    "quarante": 40, "cinquante": 50, "soixante": 60, "cent": 100, "cents": 100, "mil": 1000,
    "mille": 1000, "million": 10**6, "millions": 10**6, "milliard": 10**9, "milliards": 10**9,
    # English
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
    "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "hundred": 100, "thousand": 1000,
}  # fmt: skip
NUMBER_WORDS = set(NUMBER_VALUES)
CONNECTORS = {"et", "and"}
ORDINAL_VALUES = {
    "premier": 1, "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6,
    "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12,
    "thirteenth": 13, "fourteenth": 14, "fifteenth": 15, "sixteenth": 16, "seventeenth": 17,
    "eighteenth": 18, "nineteenth": 19, "twentieth": 20, "thirtieth": 30,
}  # fmt: skip

# Last names and first names that are also ordinary words, without accents. In lower case, "à côté
# du parc" is not Mr. Côté. A word missing from this list is masked: too much, never too little.
COMMON_WORDS = set(
    """
    abbe aime ami ange aurore avril banc baron beau berger bienvenue blanc blanche bois bon bonhomme
    boucher boulanger bourgeois breton brun buisson bureau cadet caisse cardinal chapelain chapelle
    charpentier charron chasseur chateau chene chevalier clair claire clement clerc comte constant
    cordier cote courtois cousin couture cuisinier dame desire dimanche doyen drapeau duc enfant
    etoile fabre faucher fleur fleury fontaine foret forgeron fort francais gagne garde garneau
    gendre germain grand gravel grenier gros hardi hiver houle ile jardin jean jeune joli jolie juin
    juste laurier legare lion lis loup loyer lys maire maitre major mai marchand marguerite marin
    marine marquis masse mercier meunier mineur modeste montagne moulin neveu noel noir normand
    notaire olive olivier page paradis parent pare parfait patry pecheur pepin perle petit picard
    pierre pilon plante poirier pommier pont potier potvin pre premier prevost prince provost
    prudence prudent racine rainville renard richer riviere roc roche rocher roi romain rose rosier
    roux sage sauvage sauve savant second serrurier soleil tailleur tardif tisserand toussaint
    vaillant vallee val vert victoire vigne vigneron ville violette voyer
    baker banks bell bill bird bishop black brown butcher butler carpenter carrier carter church
    clay cliff cook cooper day dean drew faith farmer field fields fisher forest forget fox frank
    frost gardener glass good grace grant gray green guy hall heath hill hope hunter ivy jack joy
    king knight lake lane law lily long love major mark marsh mason may miles mill miller moon
    paige park parker penny pierce pope porter potter price rich rivers rob rock ruby sharp shepherd
    short singer smith stone strong sue summer taylor turner wade walker ward weaver west white will
    wise wolf wood woods young
""".split()
)

# Words of two letters, without accents: "Le", "An" or "Do" are also last names.
SMALL_WORDS = set(
    """
    ah ai an as au ca ce ci de du eh en es et eu il je la le lu ma me mi ne ni nu on or ou pu sa se
    si su ta te tu un us va vu
    am at be by do go he hi if in is it my no of oh ok so to up we
    bc mb nb nl ns nt pe qc sk yt
""".split()
)

WORD = re.compile(r"[^\W\d_]+")
# Word cut at the end of a line by OCR: "QUA-⏎TRE", "nu-⏎méro".
LINE_BREAK_HYPHEN = re.compile(r"-[ \t]*\r?\n[ \t]*")
SPLIT_WORD = re.compile(r"([^\W\d_]+)-[ \t]*\r?\n[ \t]*([^\W\d_]+)")
# Between two letters, OCR may cut the word at the end of a line ("Shawini-⏎gan").
POSSIBLE_BREAK = r"(?:-[ \t]*\r?\n[ \t]*)?"


# No-break spaces and hyphens, which Word inserts by itself, hide a phone number or a postal code
# from the rules. Invisible characters would cut a name in two.
PLAIN_CHARACTERS = str.maketrans(
    dict.fromkeys("\u00a0\u2007\u202f", " ")
    | dict.fromkeys("\u2010\u2011", "-")
    | dict.fromkeys("\u00ad\u200b\u200c\u200d\u2060\ufeff", None)
    | dict(zip("ᵉʳᵒˢ", "eros", strict=True))  # "1ᵉʳ mars", "Mᵉ", "nᵒ"
    | {
        0xFB00 + i: letters
        for i, letters in enumerate(["ff", "fi", "fl", "ffi", "ffl", "st", "st"])
    }
)
# "DʼAmours", "Jean–Pierre", "418–555–0199": inside a word or a number only. Elsewhere, these are
# quotation marks and dashes.
ODD_APOSTROPHE = re.compile(r"(?<=[^\W\d_])[\u02b9\u02bc\u2018\u201b\u2032\uff07`](?=[^\W\d_])")
ODD_HYPHEN = re.compile(r"(?<=\w)[\u2012\u2013\u2212](?=\n?\w)|(?<=\d )[\u2012\u2013\u2212](?= \d)")


def composed(text: str) -> str:
    """ "é" as one character. macOS and some programs write it as two, "e" and an accent, which
    no rule expects."""
    return unicodedata.normalize("NFC", text)


def plain_characters(text: str) -> str:
    """For a document, and for a question that a person pastes."""
    text = composed(text.translate(PLAIN_CHARACTERS))
    return ODD_HYPHEN.sub("-", ODD_APOSTROPHE.sub("’", text))


# Signs of Markdown that stand between a value and the word that announces it: "le lot
# **4 377 219**", "le 1<sup>er</sup> mars". The local OCR (ocr-pdf) writes them.
PAGE_MARK = re.compile(r"\n*<!-- page PDF [^>]*-->\n*")
RAISED_NUMBER = re.compile(r"<sup>\s*(\d+)\s*</sup>")
TAGS = re.compile(r"</?(?:sup|sub|u|b|i|strong|em|mark)>", re.IGNORECASE)
EMPHASIS = re.compile(r"(?<![\\*])\*{1,3}(?=[^\s*])|(?<=[^\s\\*])\*{1,3}(?!\*)|==(?=\S)|(?<=\S)==")
ESCAPED = re.compile(r"\\([!-/:-@\[-`{-~])")


def page_break(before: str, after: str) -> str:
    """What separates two pages: a blank line, or a line break in the middle of a sentence.

    For the rules, a blank line ends the sentence: "sous le numéro" at the bottom of a page would
    no longer announce the number at the top of the next one.
    """
    ended = re.search(r"[.;:!?|]\W*$", before.rstrip()[-4:])
    return "\n\n" if ended or re.match(r"\s*(?:#|\||[-*] )", after) else "\n"


def plain_markdown(text: str) -> str:
    """The text without bold, italics, tags and escapes. Titles, lists and tables stay."""
    text = PAGE_MARK.sub(
        lambda m: page_break(text[: m.start()], text[m.end() :]) if m.start() else "", text
    )
    text = TAGS.sub("", RAISED_NUMBER.sub(r"^\1", text))
    text = re.sub(r"<br\s*/?>", " ", text)
    return html.unescape(ESCAPED.sub(r"\1", EMPHASIS.sub("", text)))


def strip_accents(word: str) -> str:
    decomposed = unicodedata.normalize("NFD", word)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


# Every accented letter of the Latin alphabets, for names from anywhere: "García", "Dvořák".
_ACCENTED = [chr(c) for c in (*range(0xC0, 0x250), *range(0x1E00, 0x1F00)) if chr(c).isalpha()]
ACCENTS: dict[str, str] = {}  # "n" -> "ÑñŃń…"
for _letter in _ACCENTED:
    if len(_base := strip_accents(_letter)) == 1 and _base.isascii():
        ACCENTS[_base] = ACCENTS.get(_base, "") + _letter
CAPITALS = "A-Z" + "".join(c for c in _ACCENTED if c.isupper())


def any_word(words, accents: dict[str, str] | None = None) -> str:
    """Pattern for any of these whole words, even cut by OCR; the longest is tried first."""
    accents = accents or {}
    options = (
        POSSIBLE_BREAK.join(accents.get(c, re.escape(c)) for c in word)
        for word in sorted(words, key=len, reverse=True)
    )
    return rf"(?<![^\W\d_])(?:{'|'.join(options)})(?![^\W\d_])"


GAP = r"(?:\s+|-\s*)"
_NUMBER_WORD = any_word(NUMBER_WORDS)
# "QUATRE CENT CINQUANTE-CINQ MILLE", "twenty-six", "vingt et un".
SPELLED_NUMBER = rf"{_NUMBER_WORD}(?:{GAP}(?:(?:et|and){GAP})?{_NUMBER_WORD})*"


def number_from_words(text: str) -> int | None:
    """Value of a number written in words; None if another word is mixed in."""
    values = NUMBER_VALUES | ORDINAL_VALUES
    words: list[str] = []
    end = 0
    for m in WORD.finditer(text):
        word = strip_accents(m.group())
        cut = words and LINE_BREAK_HYPHEN.fullmatch(text, end, m.start())
        if cut and words[-1] + word in values:
            words[-1] += word  # "SOI-⏎XANTE"
        else:
            words.append(word)
        end = m.end()
    total = current = 0
    for word in words:
        if word in CONNECTORS:
            continue
        if word not in values:
            return None
        n = values[word]
        if n >= 1000:
            total, current = total + max(current, 1) * n, 0
        elif n == 100:
            current = max(current, 1) * 100
        elif word.startswith("vingt") and current % 100 == 4:
            current += 76  # "quatre-vingt"
        elif n >= 10 and 13 <= current <= 20:
            current = current * 100 + n  # "nineteen ninety-seven"
        else:
            current += n
    return total + current if words else None
