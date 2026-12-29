# Plan: de-identify a document, then restore the answer

> Status on 2026-12-25: steps 1 to 5, 7 and 8 are done, and in step 6 Word, PDF with text and scanned PDF. Left: Excel, only if the need is confirmed.

**Decided on 2026-12-25**: each way of writing a number, a price or a date has its own label (`[PRIX_1]`, `[PRIX_1b]`), so that the text comes back identical. A name, an address or a place keeps a single label, and comes back in the case it was first met in. A shorter name ("Rousseau", "G. Rousseau") takes the number of the person and a letter.

**Goal**: a tool on the computer replaces the real values with labels, then puts them back in the answer. It knows nothing about the AI used in between.

## What the user does

1. Give a document to the tool, read the copy and approve it.
2. Give the approved copy to the AI of their choice, by hand.
3. Bring the answer back to the tool, which restores the real values.

## What we build: text files first

1. **Labels**: numbered per folder, such as `[PERSONNE_1]`.
   - Prices, places and dates are masked by default. Statutes that are cited stay readable.
   - [x] Numbered labels, prices, dates (rules alone).
   - [x] Places: Qwen4 finds them. Rules handle the city of Québec, which must not be confused with the province, and French streets without a number.
   - Measured with Qwen4 on the 8 deeds: 78 places out of 78, every name and address, nothing masked in excess. The prompt was tuned on these deeds, so the score is optimistic. On 8 other deeds of Instrumentum, a search for place clues and party names found nothing left.
   - Known miss: in deed 22, a page header cuts a price in two, and its first words stay readable. The reader can mask them during the approval.
2. **Mask**: a command that writes the copy and the label table. The original is never modified.
   - [x] `deid mask document.txt --folder dossier_01`. If the model does not answer or a detected value remains, nothing is written.
   - Copies are numbered (`document_1.txt`), because a file name often holds a client's name. The table remembers which original each one comes from.
   - An existing copy is never overwritten: delete it to mask the document again.
3. **Approve**, in the terminal: mask a passage the tool missed, or reveal a price, a place or a date.
   - One line is added to the register: which copy, when, by whom, and what was changed. It holds no real value.
   - [x] `deid approve document_1 --folder dossier_01` shows the copy, then waits for `mask`, `reveal`, `show`, `approve` or `quit`. Passages are typed at this prompt, never in the command, which the shell would remember.
   - Addresses and numbers can never be revealed. A name can, in the window only, once the person confirms that it was masked by mistake (decided on 2026-12-25, see step 9).
   - The register keeps a fingerprint (SHA-256) of the approved copy. If the file changed during the review, the approval is refused.
4. **Restore**: a command that writes the answer with the real values in a new file.
   - An unknown label is reported, never guessed.
   - [x] `deid restore answer.md --folder dossier_01` writes to `restored/`. An altered label, such as `[PRIX_1 en lettres]`, is reported too. If no label can be restored, nothing is written.
   - Tried on deed 01, masked, approved then restored: identical to the original. Qwen4, playing the outside AI, kept every label in a summary and altered two in a letter.
5. **Trial** on three fictitious deeds, whose prices, places and dates will be annotated. The first trial with an external AI needs Alain's agreement.
   - [x] Local part, on deeds 03, 22 and 23: no annotated value left in the approved copies. Deeds 03 and 23 come back identical, deed 22 apart from line breaks and the case of a name. One passage had to be masked by hand, the price cut in two of deed 22.
   - [x] Three deeds of Instrumentum the prompt was never tuned on (13, 28, 30): Claude read the copies in full and found no name of a party, address, price, full date or place of the immovable. They come back identical.
   - [x] Qwen4, playing the outside AI, summarized deeds 03, 22 and 23 without altering any label, once told to copy them exactly.
   - [x] External AI, by hand: tried by Alain on 2026-12-25, who reports that it works well. The AI, the deed and the state of the labels were not noted.
   - **Indirect clues stay readable**, and the score does not count them: the area of a lot, a profession, a family situation, a neighbouring gas station.
   - **Lenders are masked too**, decided on 2026-12-25: most of their names hold a region ("CAISSE D'ÉCONOMIE SAGUENAY-FJORD"). They get a `[SOCIETE_1]` label like any company. Measured again with the new prompt: 18 company names out of 18 in the 8 deeds, nothing else lost, one harmless extra ("Caisse populaire" alone). In 5 deeds outside the annotated set, no lender was left.
6. **Other formats**, one at a time: Word, PDF with text, scanned PDF, Excel.
   - [x] Word (`.docx`), read with the standard library, no new dependency. The copy and the restored answer are plain texts: a Word file keeps its author, comments and deleted passages.
      - Read: paragraphs, tables, text boxes, headers, footers, footnotes. Left out, and counted on screen: comments, deleted passages, images, charts, embedded files. An image can hold a name: the count tells the reader to look.
      - Word computes the numbers of its lists, they are not in the text: each becomes a dash. A reference to "paragraph 3 b)" can therefore lose its target.
      - No-break spaces and hyphens become plain ones, in text files too: they hid phone numbers, postal codes and court files from the rules. The 8 deeds and the messages hold none, so the scores stand.
      - Checked on 17 files made from the deeds by macOS, LibreOffice and Pandoc: same words as the source. Deed 20 in Word: no annotated value left. **Not checked yet**: a file saved by Microsoft Word itself.
   - [x] PDF with text, read by PDFium, the engine of Chrome (`pypdfium2`, no other dependency). `pypdf` was tried first: on the PDFs of LibreOffice it altered letters and digits, and an altered number escapes the rules.
      - A scanned page is counted, not read; a PDF without any text is refused. Also counted: images, comments, form fields, embedded files, characters that the font does not translate.
      - The trial found a leak, now closed for every format: a name glued to the mark of a note ("Lévis.1Jean-Philippe") or cut after a hyphen ("TREMBLAY-⏎AUCLAIR") stayed readable, without a word. Such names are now found whole, and `deid mask` counts what the model saw but the code did not find.
      - Measured before and after on the same answers of Qwen4: same scores on the 8 deeds and the 17 messages.
      - Checked on 15 PDFs made from the deeds by LibreOffice, LaTeX and Chrome: every word of the source. Deeds 20 and 23 in PDF: no annotated value left. **Not checked yet**: a PDF saved by Microsoft Word.
      - The header or footer that a program adds can hold the name or the folder of a file: the tool does not mask it.
   - [x] Scanned PDF, with no OCR in this project: `ocr-pdf` (Unlimited-OCR, a local model served by Ollama) writes Markdown, and `deid mask` reads it.
      - Tried on 3 fictitious scans, grey, tilted and noisy (9 pages, about 35 s each). Once the leaks below were closed, no annotated value was left, and the texts come back as the OCR read them.
      - The OCR made two kinds of errors in deed 20: a letter lost in a street name, spaces added in two numbers. The misread address is masked, but it comes back misread: the reader must compare with the scan.
      - Leaks found by the trial, now closed: numbers in bold ("le lot **4 377 219**") and "1<sup>er</sup> mars", hidden by Markdown, whose signs are now removed from `.md` files; a number separated from "sous le numéro" by a page break, in PDFs too; a court file with a space added by the OCR; a phone number, a postal code, a social insurance number or a tax number cut at the end of a line.
      - Measured before and after on the same answers of Qwen4: same scores on the 8 deeds and the 17 messages.
      - Known limit: a header or a footer between two pages can still separate a number from the words that announce it.
   - [ ] Excel.
7. **Three ideas from DocCloak**, a similar tool that runs in the browser (read on 2026-12-25). Ideas only, no code: its application is under AGPL-3.0.
   - [x] One person, one number: "Rousseau", "Gilles" or "G. Rousseau" get `[PERSONNE_1b]`, `[PERSONNE_1c]`… when "Gilles Rousseau" is `[PERSONNE_1]`. Before, the outside AI saw as many people as ways to write the name. The label stays separate if two people of the folder share the name, or if the first and last names are both there ("Jean Roy", "Jean Paul Roy"): nothing is guessed.
   - [x] Memory of the folder: the code looks in each new document for the names, addresses, places and numbers of the table, in case Qwen4 misses them. Prices and dates are left to the rules.
   - [x] A label escaped by Markdown (`[PERSONNE\_1]`) is restored; "Personne 1" in plain words is reported, never replaced.
   - Measured on the same answers of Qwen4: same scores. With the 8 deeds and the 17 messages in one folder, no false link and nothing masked in excess. If Qwen4 found nothing in documents whose values are all known, the memory alone would mask every name, company, address and place (rules alone: only 6 places).
   - Known limit: a short name met before the full one, in an earlier document, keeps its own number there.
8. **What the engine of DocCloak taught us** (DocCloak.Core, Apache License 2.0, read on 2026-12-25). Its list of past leaks was tried on this tool. No code taken; its French texts are, see `data/exam/`.
   - [x] Numbers that identify a person: one label, `[IDENTIFIANT_1]`, for health insurance, driver's licence, passport, bank account, card, plate, password, IP address. Rules only: Qwen4 finds them in some messages and misses all of them in others. Phone numbers outside North America and amounts in euros are masked too. After "NAS", a number with a typing error is now masked.
   - [x] A name that is also a word: "à côté" stays readable next to Mr. Côté. A list of words decides, for the lower case only. A word missing from the list is masked, and the text still comes back identical.
   - [x] Nothing sticks out: a name in a file name ("Vente_ROUSSEAU_Gilles.pdf"), a name or a street cut at a hyphen ("Roy-Côté", "rue des Pins-Gris", "Sainte-Anne-de-Beaupré"), two values that overlap ("Gilles ROUSSEAU ET FILS INC.").
   - [x] An exam: 8 French texts that this tool had never seen, `--set exam`.
   - Measured before and after on the same answers of Qwen4: the 8 deeds do not change. The 25 messages, 8 of them written for this step before the rules, go from 76 to 87 values out of 87, and nothing is masked in excess any more. The exam goes from 58 to 68 out of 68, but its misses were known when the rules were written: that second score proves little.
   - Blind check, on the 8 English texts of DocCloak, opened only once the rules were final: from 69 to 70 values out of 74. Left: 3 amounts in pounds and a British phone number. No name, address or company missed.
   - No false find in 32 fictitious deeds nor in 13,592 files of statutes. Section 108.1.3.1 of a regulation was first taken for an IP address: that rule is now stricter.
   - Known limits: if Mr. Côté is also written "côté", without a title nor a capital, that mention stays readable. A password that no word announces stays readable too. If a Me Page is in the folder, "Page 1 de 9" loses its first word in the copy, and gets it back when restored.
9. **A window** (started on 2026-12-25). `pywebview` shows a local page in a native window: no network port, native dialogs. The engine decides, the page only shows. The commands stay.
   - [x] Review a copy: both sheets side by side, mask a selection or typed words, leave a price, a place or a date readable, undo, approve. The page names what was not copied from the original (images, comments).
   - [x] Undo also removes from the table the labels that the correction had added. Otherwise the folder would go on masking these words in the next documents.
   - [x] Found by the tests of the window: a name selected where the line cuts it ("DU-⏎BOIS") left "DUBOIS" readable elsewhere. Both are now masked. Only the masking by hand changes, not the detection.
   - [x] Documents and folders: choose the source folder and the folder of the approved copies, mask several documents one after the other, tell which copies still match their original. A fingerprint of each original is kept in the table; an original that moved inside the source folder keeps its number. A document masked again keeps its approved copy until the new one is approved.
   - [x] The values that the model saw but that are not in the text as written are kept in the table, and the window asks the person to look for them.
   - [x] The model reads before the table is opened: a correction made in the meantime is no longer lost.
   - [x] A neutral look, at Alain's request: grey and white, no serif, colour only for the real values (burgundy) and for what can leave (green).
   - [x] Give to the AI: the question typed with the real names is masked with the labels of the folder, first by the rules, then by the local model (about 2 s). One button copies the whole message: the question, an instruction about the labels, the approved copies. The person pastes it: the tool still knows nothing about the AI.
      - Only a copy identical to the one approved can be joined. A value that a joined copy leaves readable stays readable in the question too.
      - Without the local model, the person must confirm that no name is left before copying.
      - The labels of a question that was copied stay in the table, even after an undo in a review: their number would otherwise go to someone else, and the answer would name the wrong person.
      - The clipboard is marked for this Mac only: macOS does not offer it to the other devices.
   - [x] Restore an answer: pasted on the left, shown with the real values on the right. What looks like a label but is unknown or altered is underlined. It can be copied, or saved in `restored/` as `answer_1.md`.
   - [x] Choose the local model, among those of the oMLX server, each with what was measured here. A model never measured says so. The choice is kept in `~/Depersonnalisation/settings.json` and holds for the window only: the commands and the measurements keep the one of `.env`. On our texts, on 2026-12-25, 100 s each: Qwen4 35B 155/155 (2 s per text), Qwen3.8 27B 67/68 (13 s), Qwen3-VL 30B 92/95 (4 s, 2 failures), Inkling 2 Mini 15/15 (60 s). The prompt was tuned with Qwen4.
   - [x] Found on the way: with a proxy set on the Mac, the whole text went to the proxy before the local server. None was set, so nothing left. The connection now ignores proxies and refuses redirects, and tests check both.
   - [x] Unmask the name of a person, a professional or a company that was masked by mistake, in a copy or in a question.
      - The window first tells the exact words and how many times the AI would read them. A new point to confirm appears before the approval, and the register notes the label.
      - Only the form clicked is shown: "Rousseau" stays masked when "Gilles Rousseau" is shown.
      - Once the copy is approved, the folder no longer looks for that name by itself in new documents. The model can still find it: it is then masked again. The label stays in the table, so that its number never goes to someone else.
   - [x] An icon: `deid app` makes a small app in `~/Applications` that opens the window without the Terminal. It holds no code and no key, only the place of the project. If something is missing, a dialog tells what to do; an error is told by its kind only.
   - [x] French or English, chosen at the bottom left and kept in `settings.json`. Nothing is lost when it changes in the middle of a review. The labels and the prompt stay in French; the instruction given to the AI follows the window. The menu of macOS follows at the next opening.
   - [x] One line of the list is one folder of the Mac, with all its files, and it has the name of that folder. Alain expected this; a name to invent, such as "dossier_01", told nothing. Under it, the left bar gives the place of the originals and of the approved copies. A click changes the place.
      - A folder already in the list opens. A new one is added, or takes the place of the one on view if nothing was masked there. One that moved is found again and keeps its copies.
      - The commands still take any name, so two folders of the tool can have the same originals. The list then shows the one with the most copies; `deid window --folder` opens the other. With originals in several places, only what was masked is shown.
   - [x] Ministral 3 14B, measured on 2026-12-25 like the others: 105/115, 4 s per text. It missed 8 names or places out of 63, two of them persons. Qwen4 stays the default.
   - [x] The logo of the publisher beside each model, drawn in the page since it can load nothing. Inkling and unknown models get a neutral one.
   - [x] Help in the window: one short section for each screen, open at the one on view, and one on where the data goes. It replaces a padlock in the left bar, which looked like a check and was not one. F1 or ⌘? opens it.
   - [x] The version, with what it brings: `deid --version`, and a dialog in the window.
   - Known limits: a copy approved before the fingerprints says "Non suivie" until it is made again. A scanned PDF still goes through `ocr-pdf` by hand. A folder cannot be dropped on the window yet.
10. **Linux and Windows** (2026-12-25). Alain has only a Mac and wants to spend nothing on this, so everything was tried on the Mac, with free tools.
   - [x] What depends on the system is in two files: `system.py` (clipboard, opening a file, dialogs) and `locations.py` (usual folders, folders that a cloud watches). The engine did not change, and what is sent to oMLX is the same to the byte: nothing to measure again.
   - [x] The clipboard asks each system not to keep nor share the text. On Windows, if the three marks that say so cannot be placed, the text is not copied.
   - [x] Ollama, since oMLX runs only on a Mac. Three dangers were found by trying it, and each one has its test: it cuts a long text without a word (30 000 tokens became 2 050), it offers models that run on its own servers, and it lets a model think at length. The tool asks Ollama for the exact length first, through the one address where Ollama refuses instead of cutting.
   - Checked on Linux: the tests, the window from end to end in both languages, the icon. In a container, with a stand-in for the model.
   - Checked for Windows: the tests with the Python of Windows, in Wine, except those of the connection to the model, which the emulator cannot run. The script that makes the shortcut was only read by PowerShell on Linux.
   - Never tried: the window on Windows, the tool on a real Linux or Windows computer, and Qwen4 with Ollama, whose detection is not measured.
11. **What Presidio taught us** (MIT license, its documentation read on 2026-12-28; no code taken).
   - [x] Links: the rules already found the cards, IBAN, IP addresses, passports and licences that were tried, but no web link. A name stayed readable in a link when it was also written elsewhere. A link to a page is now masked whole; the address of a site alone stays readable.
   - Known limits: a name in the address of the site itself ("www.gilles-rousseau.ca") is left to the model and to the reader, and so is the end of a link that a PDF cuts without any sign.

## It works if

- no annotated value of the three deeds remains in the copies, except those revealed on purpose;
- the restored text is identical to the original, except for the spelling of a same name (case, spaces);
- the existing tests still pass.

## Limits

- Only the window masks what the user types. A question typed straight into the AI is not checked: a real name would leave.
- The tool can miss a value. Reading the copy is the last protection.
- The AI cannot compute with a masked price, nor compare two masked dates.
- A label comes back in the form it had in the deed, which can read oddly elsewhere: "Lévis, le DEUX MILLE VINGT-SIX, le quatorze mars".
- Labels start at 1 in every folder: an answer restored with the wrong folder can receive the names of another one, without any warning.
- De-identified is not anonymized: the law still applies. Fictitious data only, until a jurist gives an opinion.

## Later, if the need is confirmed

- Automatic watching of a folder.

## Where the files go

`~/Depersonnalisation/dossier_01/` holds the copies, the label table and the register: outside git, Syncthing and iCloud. Only the owner of the session can read them.

- `table.json`: the label table, with the real values, those of the questions too. It never leaves this computer.
- `to_review/`: the copies nobody has approved yet.
- `approved/`: the copies a person has approved, the only ones to give to an AI.
- `register.jsonl`: one line per approval.
- `restored/`: the answers with the real values. They never go back to an AI.

Beside the folders, `.lock` is always empty. A program takes it while it writes, so that the window and a command do not erase each other's labels.
