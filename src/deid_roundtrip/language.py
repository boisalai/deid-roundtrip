"""The language of the window: French or English.

A sentence is written in French where it is used, and page/english.json gives its English. The
labels, the documents and the prompt of the detector do not depend on it: detection was measured
with French labels and a French prompt.
"""

import json
from pathlib import Path

from deid_roundtrip.models import read_settings

ENGLISH: dict[str, str] = json.loads(
    (Path(__file__).with_name("page") / "english.json").read_text(encoding="utf-8")
)


def say(french: str, **values: object) -> str:
    """The sentence in the language of the person; "{name}" stands for a value."""
    sentence = ENGLISH.get(french, french) if read_settings().language == "en" else french
    return sentence.format(**values) if values else sentence
