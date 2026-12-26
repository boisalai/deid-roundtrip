# deid-roundtrip

De-identify a document on your own machine, use the copy with the AI of your choice, then restore the real values in the answer.

1. The tool replaces names, addresses, places, numbers, prices and dates with labels such as `[PERSONNE_1]`.
2. You read the copy, correct it and approve it.
3. You give the approved copy to an AI. The tool plays no part in this step.
4. The tool puts the real values back in the answer.

> Prototype, fictitious data only. De-identified is not anonymized: the label table makes the process reversible, and the context can still identify someone. This is not legal advice.

## Status

The three steps work: mask, approve, restore. All three are done in a window or in the Terminal. `mask` reads text files (`.txt`, `.md`), Word files (`.docx`) and PDFs that hold text (`.pdf`). A scanned PDF goes through an OCR first, see below. The copy is always a plain text: the file itself, with its author, comments and deleted passages, is never handed over. Next steps: see [docs/plan.md](docs/plan.md).

## How it works

- **Rules** find numbers and fixed forms: lots, land register numbers, minutes, postal codes, emails, phone numbers, social insurance numbers, prices and dates. They also find the numbers that identify a person (health insurance, driver's licence, passport, bank account, card, password), and tell the city of Québec from the province.
- **A local LLM** (Qwen4, served by oMLX) finds names, addresses and places. It returns strings; the code locates them in the text.
- **Labels** keep one number per value and one letter per way of writing it: "TROIS CENT MILLE DOLLARS (300 000 $)" becomes `[PRIX_1]` and "300 000 $" becomes `[PRIX_1b]`. The restored text is identical, except for the case of a name and for line breaks.
- **Verification** blocks the output if a detected value remains.

Everything runs locally. The model connection refuses any host other than this machine, ignores the proxies set on it and follows no redirect.

## Getting started

```bash
uv sync
uv run pytest
uv run python -m deid_roundtrip.evaluation
```

To use the local model, copy `.env.example` to `.env`, fill it in and start the server. Then open the window, or use the commands to mask a document, approve the copy and restore the answer. The last command measures detection:

```bash
uv run --env-file .env deid window
uv run --env-file .env deid mask document.txt --folder dossier_01
uv run deid approve document_1 --folder dossier_01
uv run deid restore answer.md --folder dossier_01
uv run --env-file .env python -m deid_roundtrip.evaluation --detector llm
```

To open the window without the Terminal, make its icon once on each Mac:

```bash
uv run deid app
```

It makes a small app, `Dépersonnaliser`, in `~/Applications`. Find it with Spotlight, or drag it to the Dock. The app holds no code and no key: it starts this project, with its `.env`. If the project moves, run the command again. oMLX still has to be open.

Three sets of texts measure detection: the deeds, short messages (`--set messages`), and an exam written by someone else (`--set exam`), taken from [DocCloak.Core](https://github.com/WLojek/DocCloak.Core) under the Apache License 2.0.

**The window** has five screens. It opens no network port, and its page can neither load nor send anything. macOS only for now.

- **Documents** shows every original facing its copy, and tells if they still match: to review, original changed since the masking, copy changed since its approval, no copy yet, original missing. A fingerprint (SHA-256) of each side is compared, not a date. You choose the folder of the originals, which is only read, and the folder of the approved copies. A place that iCloud, another cloud, Syncthing or Git watches is refused. The label table never leaves `~/Depersonnalisation/`.
- **Review** shows the real values and the copy side by side, line by line. Select words to mask them everywhere, click a label to leave a price, a place or a date readable, undo with ⌘Z. A name masked by mistake can be shown too, after a confirmation; an address or a number never can. The approval waits until you have confirmed each point to look at. The left sheet is rebuilt from the copy and the label table: a name can differ from the original by its case or a line break. "Ouvrir l'original" opens the file itself.
- **Give to the AI**: type your question with the real names. The window masks it with the same labels as the copies, then the local model reads it again. One button copies the question, an instruction about the labels and the approved copies you ticked. You paste that message where you want.
- **Restore**: paste the answer to read it with the real values. A label that is unknown or altered is underlined, never guessed. Copy the text, or save it in `restored/`.
- **Local model**: choose among the models of the server, with what each one found on our fictitious texts. The choice holds for the window; the commands use the one of `.env`.

**Scanned PDFs**: read them first with a local OCR that writes Markdown, such as [Unlimited-OCR](https://github.com/boisalai/Unlimited-OCR), then mask the `.md` file. Keep that file outside the repository, since it holds the real values. Compare it with the scan: a word the OCR misread comes back misread in the answer.

```bash
~/Code/Unlimited-OCR/ocr-pdf ~/Depersonnalisation/scan.pdf -o ~/Depersonnalisation/scan.md
uv run --env-file .env deid mask ~/Depersonnalisation/scan.md --folder dossier_01
```

The copy goes to `~/Depersonnalisation/dossier_01/to_review/`, then to `approved/` once you have approved it, or to the folder you chose in the window. Documents of one folder share their labels. Give an AI the approved copy only, never `table.json` nor the files of `restored/`, which hold the real values. Ask the AI to copy the labels exactly, without adding anything inside the brackets, and tell it that a letter after the number marks the same thing written another way: `[PERSONNE_1b]` ("Rousseau") is the person of `[PERSONNE_1]` ("Gilles Rousseau").
