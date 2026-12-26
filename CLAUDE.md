# deid-roundtrip

A local tool that de-identifies a document, then restores the real values in the answer. It knows nothing about the AI used in between. The plan is in `docs/plan.md`; this file only holds the working rules.

## Absolute rules

- **Fictitious data only**, never real client data, even de-identified. The notary's professional secrecy applies (Quebec's Notaries Act, s. 14.1).
- **Everything runs on this computer.** The only connection is to the local server of the model, oMLX or Ollama; `local_model.py` refuses any other host and the cloud models of Ollama, and `__init__.py` turns off Pydantic AI's update check. Never add a client for a remote AI.
- **No text, label table or register in the repository.** Processed documents go to `~/Depersonnalisation/`, outside git, Syncthing and iCloud. Only the approved copies can go to another folder that the person chose; the code refuses one that git, Syncthing or a cloud watches.
- **Never commit a secret**: the server key lives in `.env`, ignored by git. Never print it.
- **Say "de-identified", never "anonymized".** The label table makes the process reversible, so the output is still personal information (Quebec's private sector privacy Act, P-39.1, ss. 12 and 23).
- **Quote the law word for word, never from memory.** Source: the canon in the Droit vault, `~/Workspace/Obsidian/Droit/canon/legislation/`, then LégisQuébec.
- **The tool assists, the person decides**: nothing is handed over before a human has approved the copy.

## Language

- Code, tests, documentation and commits: English.
- Conversation with Alain: French, short sentences, plain words.
- The window speaks French and English. Its sentences are written in French where they are used, through `say`; `page/english.json` gives their English. A test fails if one is missing. In French, the window and the tutorial say "vous", never "tu". The tutorial exists in both languages too: change both.
- Labels (`[PERSONNE_…]`), the detector's prompt and its output schema: French, because the documents are in French. The scores were measured with that prompt; changing it means measuring again.

## Commands

```bash
uv sync                                                      # install
uv run pytest                                                # tests, offline
uv run ruff check . && uv run ruff format .                  # quality
uv run --env-file .env deid mask document.docx --folder dossier_01  # .docx, .pdf, .txt or .md; writes to ~/Depersonnalisation/
uv run deid approve document_1 --folder dossier_01           # read, correct, approve
uv run --env-file .env deid window                           # documents, masking and review, in a window
uv run deid app                                              # makes the icon: an app in ~/Applications that opens this window
uv run deid restore answer.md --folder dossier_01            # real values back, in restored/
uv run python -m deid_roundtrip.evaluation [--detail]        # score, rules alone
uv run --env-file .env python -m deid_roundtrip.evaluation --detector llm [--detail]          # rules and Qwen4
uv run --env-file .env python -m deid_roundtrip.evaluation --set messages --detector llm      # short messages
uv run --env-file .env python -m deid_roundtrip.evaluation --set exam --detector llm          # texts of someone else: never adjust a rule to them
```

The oMLX server does not start by itself: launch it from the app before any run with `--detector llm`.

Run one measurement at a time: Qwen4 gives the same answer every time when it is alone, but its answers change when the server handles several texts at once.

## Method

- Propose a plan before coding, then move in small, testable steps.
- Keep it simple: Alain set aside an earlier, more complex design. Add a feature only when the need is confirmed.
- Measure detection before and after any change to the rules or the prompt.
- Check the official Pydantic AI documentation for any API, never from memory.
- The version is in `__init__.py`, `pyproject.toml`, `CHANGELOG.md` and the dialog of the window: change them together.
- Commits: `type(scope): description`. Commit or push only when Alain asks.

## Origin of the engine

`masking.py`, `llm_detector.py` and `evaluation.py` were translated from Instrumentum (`~/Code/instrumentum`, commit `eebce96`) on 2026-12-25, with identical behaviour at first (commit `76a276a`). Numbered labels, prices, dates and places came after, here only, and the prompt changed with them. The two copies are separate: a fix made here does not reach Instrumentum, and the reverse. If this tool proves itself, Instrumentum will use this engine and drop its own.
