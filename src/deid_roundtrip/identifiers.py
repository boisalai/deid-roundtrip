"""What identifies a person: health insurance, driver's licence, passport, bank account, card,
password, link to a page. Rules only.

Two ways to find them:
- a fixed form, enough by itself: "ROUG 8403 0312", a card number, an IBAN;
- a word that announces the number: "compte 123456-7", "NIP : 4821".

Lots, land register, enterprise and social insurance numbers are elsewhere (masking.py).
"""

import re

Span = tuple[int, int]

# Between two groups. In a PDF every line ends with a real break, which can fall there.
_S = r"(?:[ \u00a0\u202f-]|[ -]?\n)"
# Neither a letter nor a digit around: "_" is allowed, for file names.
_START, _END = r"(?<![^\W_])", r"(?![^\W_])"

# --- Fixed forms --------------------------------------------------------------------------

# Quebec health insurance: 4 letters of the name, the birth date as yymmdd (51 to 62 for the month
# of a woman), 2 digits. In lower case, only in one block.
_YEAR_MONTH = r"\d{2}(?:[05][1-9]|[16][0-2])"
_DAY = r"(?:0[1-9]|[12]\d|3[01])"
HEALTH_CARD = re.compile(
    rf"{_START}(?:[A-Z]{{4}}{_S}?{_YEAR_MONTH}{_S}?{_DAY}\d{{2}}"
    rf"|[a-z]{{4}}{_YEAR_MONTH}{_DAY}\d{{2}}){_END}"
)
# A letter, then 12 digits (Quebec: R2512-030384-06) or 14 (Ontario: R2512-03038-40612).
DRIVER_LICENCE = re.compile(
    rf"{_START}[A-Za-z]\d{{4}}(?:{_S}?\d{{6}}{_S}?\d{{2}}|{_S}?\d{{5}}{_S}?\d{{5}}){_END}"
)
# Vehicle: 17 letters and digits, without I, O or Q.
VEHICLE = re.compile(rf"{_START}(?=\d*[A-Z])(?=(?:[A-Z]*\d){{5}})[A-HJ-NPR-Z\d]{{17}}{_END}")
# Country, 2 digits, then groups of 4. From the third group on, each holds a digit: the words in
# capitals that follow are not taken along.
IBAN = re.compile(
    rf"{_START}[A-Z]{{2}}\d{{2}}{_S}?[A-Z\d]{{4}}(?:{_S}?(?=[A-Z]*\d)[A-Z\d]{{4}}){{2,6}}"
    rf"(?:{_S}?(?=[A-Z]*\d)[A-Z\d]{{1,3}})?{_END}"
)
# 4 groups of 4, 4-6-5 (American Express), or a run of 13 to 19 digits. Neither four years in a
# row nor a part of a web address.
CARD = re.compile(
    rf"(?<![\w/-])(?!(?:(?:19|20)\d\d\W){{3}})(?:\d{{4}}{_S}\d{{4}}{_S}\d{{4}}{_S}\d{{4}}"
    rf"|3\d{{3}}{_S}\d{{6}}{_S}\d{{5}}|\d{{13,19}})(?![\w-])"
)
FIXED_FORMS = (HEALTH_CARD, DRIVER_LICENCE, VEHICLE, IBAN, CARD)

_BYTE = r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)"
IP_ADDRESS = re.compile(rf"(?<![\w.])(?:{_BYTE}\.){{3}}{_BYTE}(?!\.?\w)")
IP_WORD = re.compile(r"\bIP\b[^\d\n]{0,20}$")

# A link to a page: "https://exemple.ca/clients/gilles-rousseau?id=4821". It can hold a name, or
# open a file by itself. The address of a site alone stays readable: "www.exemple.ca". Without
# "https" nor "www", the usual endings only: "M.Roy/Mme Côté" is no link.
_IN_LINK = r"[^\s<>\"«»“”|\[\]]"
_ENDINGS = "ca|com|org|net|info|fr|gov|edu|eu|io|co|me|app|quebec|be|ly|gl|gle"
_SITE = rf"(?:(?:https?://|ftp://|www\.)(?:(?![/?#]){_IN_LINK})+|(?:[a-z\d-]+\.)+(?:{_ENDINGS}))"
# In a PDF, a long link goes on after the end of the line; it is then cut after one of these signs.
LINK = re.compile(
    rf"(?<![\w@./-])(?:{_SITE}[/?#](?={_IN_LINK}*\w){_IN_LINK}+(?:(?<=[/_=&?%-])\n{_IN_LINK}+)*"
    rf"|(?:https?|ftp)://[^\s/?#@]+@{_IN_LINK}+)",  # a user name, and often a password
    re.IGNORECASE,
)

PASSWORD = re.compile(
    r"\b(?:mots? de passe|mdp|passwords?|passcode|code d['’]acc[èe]s|access code)\b"
    r"[^:\n.]{0,40}?(?P<sign>:|\best\b|\bis\b)\s*"
    r"(?:[«“\"]\s*(?P<quoted>[^«»“”\"\n]{4,40}?)\s*[»”\"]"
    r"|(?P<value>\S{4,})(?P<alone>[ \t]*(?:\n|$))?)",
    re.IGNORECASE,
)

# --- Numbers announced by a word ----------------------------------------------------------

# From the word to the number: other words ("compte à la Banque Nationale :"), but neither a digit
# nor the end of the sentence, and one line break at most. Where 3 or 4 digits are enough, only
# "numéro" can stand between: "une institution de 450 employés".
_WORDS = r"(?:[^\d\n.;!?\x00]|(?<=\bno)\.){0,45}?"
_FAR = rf"{_WORDS}\n?{_WORDS}"
_NEAR = r"(?:[^\w\x00]|\b(?i:no|n°|num[ée]ro|number|est|is|le)\b){0,8}?"
# Groups of letters and digits, each with a digit, but for a first one in capitals ("GA 302914").
_NUMBER = r"(?:[A-Z]{1,5}[ -])?[A-Za-z]{0,5}\d[A-Za-z\d]*(?:(?: |-\n?)[A-Z]{0,3}\d[A-Z\d]*)*"
_PLATE = r"(?=[A-Z\d]*[ -]?[A-Z\d]*[A-Z])(?=[A-Z]*[ -]?[A-Z]*\d)[A-Z\d]{1,4}[ -]?[A-Z\d]{2,6}"

ANNOUNCED = [
    # words, gap, number, least count of digits
    (
        r"(?i:assurance[ -]maladie|health (?:insurance|card)|permis de conduire"
        r"|driver['’]?s?['’]? licen[cs]e|passe?port|s[ée]curit[ée] sociale|social security"
        r"|carte (?:de cr[ée]dit|de d[ée]bit|bancaire|d['’]identit[ée])|(?:credit|debit) card"
        r"|visa|master ?card|american express)|RAMQ|NAM|SSN",
        _FAR, _NUMBER, 6,
    ),
    (r"(?i:comptes?(?! rendu| tenu)|folios?|accounts?|iban)", _FAR, _NUMBER, 5),
    (r"(?i:transit|succursale|branch|routing)", _NEAR, _NUMBER, 4),
    (r"(?i:institution)|CVV|CVC", _NEAR, _NUMBER, 3),
    (r"NIP|PIN", _WORDS, r"\d{4,8}", 4),
    (r"(?i:plaques?|immatricul[ée]+s?|immatriculation|licen[cs]e plate)", _WORDS, _PLATE, 2),
]  # fmt: skip
ANNOUNCED = [
    (re.compile(rf"{_START}(?:{words}){_END}{gap}{_START}({number}){_END}(?![.,]\d)"), digits)
    for words, gap, number, digits in ANNOUNCED
]
YEARS = re.compile(r"(?:19|20)\d\d-(?:19|20)\d\d")


def end_of_link(text: str, start: int, end: int) -> int:
    """Without the punctuation of the sentence, nor the parenthesis around the link."""
    while text[end - 1] in ".,;:!?'’*" or (
        text[end - 1] == ")" and text.count(")", start, end) > text.count("(", start, end)
    ):
        end -= 1
    return end


def find_identifiers(text: str) -> list[Span]:
    """What a fixed form is enough to recognize, links and passwords."""
    found = [m.span() for pattern in FIXED_FORMS for m in pattern.finditer(text)]
    found += [(m.start(), end_of_link(text, *m.span())) for m in LINK.finditer(text)]
    for m in IP_ADDRESS.finditer(text):
        # "article 108.1.3.1" has the same form, and a statute stays readable: the word "IP" is
        # needed, or two parts above 99.
        large = len(re.findall(r"\d{3}", m.group())) >= 2
        if large or IP_WORD.search(text, max(0, m.start() - 30), m.start()):
            found.append(m.span())
    for m in PASSWORD.finditer(text):
        if m["quoted"]:
            found.append(m.span("quoted"))
            continue
        value = m["value"].rstrip(".,;:)" if m["alone"] else ".,;:!?)")
        # "le mot de passe est obligatoire", "mot de passe : voir le courriel" give nothing away.
        if re.search(r"[^\w'’-]|[\d_]", value) or (m["sign"] == ":" and m["alone"]):
            found.append((m.start("value"), m.start("value") + len(value)))
    return found


def find_announced(text: str, taken: list[Span]) -> list[Span]:
    """Numbers announced by a word. What the other rules found (`taken`) stays theirs: "le solde du
    compte est payable le 14 mars 2026"."""
    hidden = list(text)
    for start, end in taken:
        hidden[start:end] = "\x00" * (end - start)
    hidden = "".join(hidden)
    return [
        m.span(1)
        for pattern, digits in ANNOUNCED
        for m in pattern.finditer(hidden)
        if sum(c.isdigit() for c in m.group(1)) >= digits and not YEARS.fullmatch(m.group(1))
    ]
