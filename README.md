# deid-roundtrip

De-identify a document on your own machine, use the copy with the AI of your choice, then restore the real values in the answer.

1. The tool replaces names, addresses, places, numbers, prices and dates with labels such as `[PERSONNE_1]`.
2. You read the copy, correct it and approve it.
3. You give the approved copy to an AI. The tool plays no part in this step.
4. The tool puts the real values back in the answer.

> Prototype, fictitious data only. De-identified is not anonymized: the label table makes the process reversible, and the context can still identify someone. This is not legal advice.

## Status

The commands that mask a text file and approve a copy work. The command to restore an answer is not written yet: see [docs/plan.md](docs/plan.md).

## How it works

- **Rules** find numbers and fixed forms: lots, land register numbers, minutes, postal codes, emails, phone numbers, social insurance numbers, prices and dates. They also tell the city of Québec from the province.
- **A local LLM** (Qwen4, served by oMLX) finds names, addresses and places. It returns strings; the code locates them in the text.
- **Labels** keep one number per value and one letter per way of writing it: "TROIS CENT MILLE DOLLARS (300 000 $)" becomes `[PRIX_1]` and "300 000 $" becomes `[PRIX_1b]`. The restored text is identical, except for the case of a name and for line breaks.
- **Verification** blocks the output if a detected value remains.

Everything runs locally. The model connection refuses any host other than this machine.

## Getting started

```bash
uv sync
uv run pytest
uv run python -m deid_roundtrip.evaluation
```

To use the local model, copy `.env.example` to `.env`, fill it in and start the server. To mask a document, read and approve the copy, then to measure detection:

```bash
uv run --env-file .env deid mask document.txt --folder dossier_01
uv run deid approve document_1 --folder dossier_01
uv run --env-file .env python -m deid_roundtrip.evaluation --detector llm
```

The copy goes to `~/Depersonnalisation/dossier_01/to_review/`, then to `approved/` once you have approved it. Documents of one folder share their labels. Give an AI the approved copy only, never `table.json`, which holds the real values.
