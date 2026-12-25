# Exam: texts written by someone else

Eight short French texts (email, chat, invoice, contract, form…), all fictitious. The rules and the prompt are **never adjusted to them**: a miss here is reported, and fixed only if our own texts or rules call for it.

- **Source**: [DocCloak.Core](https://github.com/WLojek/DocCloak.Core), file `eval/multilang/corpus/fr.mts`, commit `782a852`. Copyright 2026 Witold Lojek, Apache License 2.0 (see `LICENSE` and `NOTICE`; the fonts that `NOTICE` mentions are not used here).
- **Changes**: the texts are unchanged. The annotations were converted to our format and to our categories: a postal code and a city are separated from the address, and card, bank, social security numbers and IP addresses are all `IDENTIFIANT`.

```bash
uv run --env-file .env python -m deid_roundtrip.evaluation --set exam --detector llm --detail
```
