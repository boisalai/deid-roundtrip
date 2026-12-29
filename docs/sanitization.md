# The sanitization standard

To sanitize a document is to remove what identifies people before the document leaves your hands. This page tells what the tool removes, what it leaves, and what it cannot promise.

**This is the project's own standard.** No public body wrote it or approved it. It says what the code does today, so that you can judge if it is enough for you.

## The six rules

1. **What identifies someone directly is always masked.** You cannot show an address or a number again, even by mistake.
2. **What helps to identify someone is masked by default.** You may show a price, a place or a date, one by one, when the AI needs it.
3. **One value, one label.** The same person has the same label in every document of a folder. The AI can follow who does what without knowing who it is.
4. **When in doubt, nothing is written.** If the local model does not answer, or if a detected value remains in the copy, there is no copy.
5. **A person decides.** No copy is given before someone has read it in full and approved it.
6. **Everything stays on the computer.** The model runs on it. The label table never leaves `~/Depersonnalisation/`.

## What is masked

| Label | What it replaces | Can you show it? |
| --- | --- | --- |
| `PERSONNE` | Name of a person | Only if masked by mistake |
| `PROFESSIONNEL` | Name of a notary, a land surveyor or another professional | Only if masked by mistake |
| `SOCIETE` | Name of a company, lenders included | Only if masked by mistake |
| `ADRESSE` | Civic number and street, with the apartment | No |
| `CODE_POSTAL` | Postal code | No |
| `TELEPHONE`, `COURRIEL` | Phone number, email | No |
| `DATE_NAISSANCE` | Date of birth, and the same day wherever the document writes it | No |
| `NAS` | Social insurance number | No |
| `IDENTIFIANT` | Health insurance, driver's licence, passport, bank account, card, password, licence plate, link to a web page | No |
| `LOT`, `INSCRIPTION`, `MINUTE` | Lot, registration number at the land register, minute of a notary | No |
| `NEQ`, `TAXE`, `DOSSIER` | Enterprise number, tax number, court file | No |
| `NUMERO` | Any other number of a person or a file, and what you mask by hand as "Other" | No |
| `PRIX` | Amount of money | Yes |
| `LIEU` | City, registration division, district, foreign country, street without a number | Yes |
| `DATE` | Full date | Yes |

"Only if masked by mistake" is for a word that points to nobody you must protect: a common word that the model took for a person, or a famous architect. The window then shows you what the AI would read, and asks you to confirm.

## What stays readable

- Statutes and their sections: "article 1785 du Code civil du Québec".
- Provinces and Canada.
- Professions, ages and civil status.
- A year alone, a rate, an area.
- The address of a site alone: "www.exemple.ca". A link to a page of this site is masked, even a page of LégisQuébec: the tool cannot tell which page gives someone away.

The AI needs these words to understand the text. But **they can identify someone when they are put together**. "Infirmière" says little. "The only nurse on the island, 42 years old" can be enough. The tool does not see this. You do, when you read the copy: select the words and mask them.

## What is never handed over

The copy is a plain text. The original file stays where it is, and the tool never changes it. So these do not leave with the copy:

- the name of the file, which often holds the name of a client: the copy is called `document_1.txt`;
- the author and the other properties of a Word file;
- the comments and the deleted passages of a Word file;
- the images. The tool counts them and asks you to look at the original.

## De-identified is not anonymized

Quebec's private sector privacy Act (*Loi sur la protection des renseignements personnels dans le secteur privé*, RLRQ, c. P-39.1) tells the two apart. The quotes are in French, word for word.

**De-identified**, section 12: a piece of personal information is « dépersonnalisé lorsque ce renseignement ne permet plus d'identifier directement la personne concernée ».

**Anonymized**, section 23: it is anonymized « lorsqu'il est, en tout temps, raisonnable de prévoir dans les circonstances qu'il ne permet plus, de façon irréversible, d'identifier directement ou indirectement cette personne ».

| | De-identified | Anonymized |
| --- | --- | --- |
| Can one go back? | Yes, with the label table | No, it is irreversible |
| Can the context identify someone? | Yes, it is possible | No, not even indirectly, as far as one can reasonably foresee |
| **What this tool makes** | **This one** | Never |

Two consequences:

- **The copy still calls for care.** Section 2 calls personal information « tout renseignement qui concerne une personne physique et permet, directement ou indirectement, de l'identifier ». A copy whose context points to someone still fits those words.
- **The duty of care goes on.** Under section 12, a person who carries on an enterprise and uses de-identified information « doit prendre les mesures raisonnables afin de limiter les risques que quiconque procède à l'identification d'une personne physique à partir de renseignements dépersonnalisés ».

A notary has one more duty, in section 14.1 of the *Loi sur le notariat* (RLRQ, c. N-3): « Le notaire doit conserver le secret absolu des confidences qu'il reçoit en raison de sa profession. »

This page is a support for thinking, not a legal opinion. Whether a copy meets the law, and whether you may give it to a given AI, is for a jurist to say. This prototype is for fictitious data only.

Sources, on LégisQuébec: [P-39.1](https://www.legisquebec.gouv.qc.ca/fr/document/lc/p-39.1), consulted on 2026-12-19 for section 12 and on 2026-12-01 for sections 2 and 23; [N-3](https://www.legisquebec.gouv.qc.ca/fr/document/lc/n-3), consulted on 2026-12-19.

## What was measured

On 2026-12-25, with the rules and Qwen4 together, on fictitious texts:

| Texts | Values found | What the score is worth |
| --- | --- | --- |
| 25 short messages and 8 exam texts | 155 out of 155 | Optimistic: some rules were written after seeing what was missed |
| 8 English texts, opened once the rules were final | 70 out of 74 | More honest. Missed: 3 amounts in pounds and a British phone number |

A perfect score on known texts does not promise a perfect score on yours.

## What the tool cannot do

- It can miss a value. **Your reading is the last protection.**
- It does not see that several harmless details, put together, point to one person.
- It does not check what you type straight into an AI. Write your question in the window, which masks it.
- A password that no word announces stays readable.
- The AI cannot compute with a masked price, nor compare two masked dates. Show them if you need to.
