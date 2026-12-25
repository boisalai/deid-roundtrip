# Plan: de-identify a document, then restore the answer

> Status on 2026-12-25: project created, engine copied from Instrumentum. None of the steps below has started.

**Goal**: a tool on the Mac replaces the real values with labels, then puts them back in the answer. It knows nothing about the AI used in between.

## What the user does

1. Give a document to the tool, read the copy and approve it.
2. Give the approved copy to the AI of their choice, by hand.
3. Bring the answer back to the tool, which restores the real values.

## What we build: text files first

1. **Labels**: numbered per folder, such as `[PERSONNE_1]`. Today the engine uses a digest (`[PERSONNE_a3f9c1]`).
   - Prices, places and dates are masked by default. Statutes that are cited stay readable.
2. **Mask**: a command that writes the copy and the label table. The original is never modified.
3. **Approve**, in the terminal: mask a passage the tool missed, or reveal a price, a place or a date.
   - One line is added to the register: which copy, when, by whom, and what was changed. It holds no real value.
4. **Restore**: a command that writes the answer with the real values in a new file.
   - An unknown label is reported, never guessed.
5. **Trial** on three fictitious deeds, whose prices, places and dates will be annotated. The first trial with an external AI needs Alain's agreement.
6. **Other formats**, one at a time: Word, PDF with text, scanned PDF, Excel.

## It works if

- no annotated value of the three deeds remains in the copies, except those revealed on purpose;
- the restored text is identical to the original, except for the spelling of a same name (case, spaces);
- the existing tests still pass.

## Limits

- Nothing checks what the user types: a real name in the question would leave.
- The tool can miss a value. Reading the copy is the last protection.
- The AI cannot compute with a masked price, nor compare two masked dates.
- De-identified is not anonymized: the law still applies. Fictitious data only, until a jurist gives an opinion.

## Later, if the need is confirmed

- A window that makes approval easier, a check on what the user types, automatic watching of a folder.

## Where the files go

`~/Depersonnalisation/dossier_01/` holds the copies, the label tables and the register: outside git, Syncthing and iCloud.
