# Data

**Everything in this folder is fictitious.** Names, addresses, lot numbers, cadastres, prices and dates are invented. Never put a real document here, even de-identified.

## Files

- `deed_NN.txt`: a fictitious notarial deed, which always starts with "DOCUMENT FICTIF";
- `deed_NN.annotations.json`: the strings to mask in that deed, as written, with their category;
- `messages.annotations.json`: 25 short fictitious messages (instructions, emails, answers, tool results), with the same annotations. Some have nothing to mask, to measure precision;
- `practice/`: the two folders of the tutorial, in French and in English. They hold what a real folder holds: a Word file with a comment, a deleted passage and a sketch, a PDF, a scanned PDF, an email and a spreadsheet. They measure nothing;
- `exam/`: 8 fictitious texts written by someone else, under their own licence. No rule is ever adjusted to them, see `exam/README.md`.

The numbers are those of the source files in Instrumentum (`acte_fictif_NN`), hence the gaps.

| Deed | Why |
| --- | --- |
| 01 | Short and simple |
| 03 | Company as seller, with a representative; intervening creditor |
| 06 | Address and postal code abroad, mandatary |
| 09 | Short, from OCR: cut words, "O" for "0" |
| 10 | Short, in English |
| 20 | Long: minor and date of birth, tutorship, NEQ, court file, old cadastre |
| 22 | Long, from OCR: page headers, succession, index of immovables |
| 23 | Long, in English: company, NEQ, neighbouring lots |

## Annotation rules

```json
{"entities": [
  {"category": "PERSONNE", "text": "Jean-Philippe TREMBLAY-AUCLAIR"},
  {"category": "LOT", "text": "14", "context": "ancien lot 14"}
]}
```

- A string stands for **all its occurrences**. Spaces and line breaks are interchangeable; an OCR cut is written as is ("QUA-\nTRE").
- Each written form of a name is annotated separately ("Gérard PELLETIER", "GÉRARD PELLETIER", "PELLETIER G."). Nested annotations of the same category are merged.
- `context` restricts a string that is too short to its occurrences within that context.

| Category | What is annotated |
| --- | --- |
| `PERSONNE` | Name of a natural person, without title: parties, representatives, intervening persons, previous owners, deceased, heirs, signatories |
| `PROFESSIONNEL` | Name of a notary, land surveyor or other professional acting as such |
| `SOCIETE` | Name of a legal person that is a party, or of a lender; not municipalities or public bodies |
| `ADRESSE` | Civic number, street, apartment or office; neither the city, nor the province, nor a street without a number |
| `CODE_POSTAL` | Any postal code, Canadian or foreign, even distorted by OCR |
| `LIEU` | Name of a place: city, village or municipality, registration division, judicial district, township or parish, foreign city or country, and a street without a number. The name alone: neither "Ville de" nor "circonscription foncière de" |
| `DATE_NAISSANCE` | Date of birth, as written |
| `LOT` | Any lot number, in digits or spelled out and followed by the digits in parentheses |
| `INSCRIPTION` | Registration number in the land register |
| `MINUTE` | Minute number of a notary or land surveyor |
| `NEQ`, `TAXE`, `DOSSIER`, `NAS`, `TELEPHONE`, `COURRIEL` | Enterprise number, GST and QST numbers, court file, social insurance number, phone, email |
| `IDENTIFIANT` | Number of a health insurance card, driver's licence, passport, foreign social security, bank account, branch, payment card, vehicle or plate; IP address, password, PIN |
| `PRIX` | Any amount of money, the spelled-out form and the digits in parentheses together |
| `DATE` | Day and month, with the year if there is one; in the heading, from the year to the month ("DEUX MILLE VINGT-SIX, le quatorze mars") |
| `NUMERO` | Any other number that refers to a person or a file |

Left readable on purpose: the province ("province de Québec", "(Québec)", "cadastre du Québec") and Canada, a time zone ("America/Toronto"), the kind of a lender without its name ("Caisse populaire"), a range number ("rang 3"), a year alone ("pour l'année 2026"), a month alone, percentages and measures. The city of Québec is masked: its annotation needs a `context` that holds the city only.

These rules are provisional: a notary has not validated them.
