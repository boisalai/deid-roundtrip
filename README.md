# deid-roundtrip

De-identify a document on your own machine, use the copy with the AI of your choice, then restore the real values in the answer.

1. The tool replaces names, addresses and numbers with labels such as `[PERSONNE_a3f9c1]`.
2. You read the copy, correct it and approve it.
3. You give the approved copy to an AI. The tool plays no part in this step.
4. The tool puts the real values back in the answer.

> Prototype, fictitious data only. De-identified is not anonymized: the label table makes the process reversible, and the context can still identify someone. This is not legal advice.

## Status

The masking engine and its evaluation work. The commands to mask, approve and restore a document are not written yet: see [docs/plan.md](docs/plan.md).

## How it works

- **Rules** find numbers and fixed forms: lots, land register numbers, minutes, postal codes, emails, phone numbers, social insurance numbers.
- **A local LLM** (Qwen4, served by oMLX) finds names and addresses. It returns strings; the code locates them in the text.
- **Verification** blocks the output if a detected value remains.

Everything runs locally. The model connection refuses any host other than this machine.

## Getting started

```bash
uv sync
uv run pytest
uv run python -m deid_roundtrip.evaluation
```

To use the local model, copy `.env.example` to `.env`, fill it in, start the server, then:

```bash
uv run --env-file .env python -m deid_roundtrip.evaluation --detector llm
```
