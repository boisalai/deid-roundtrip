"""What a person gives to an AI: the approved copies, and a question masked like them.

The tool never talks to that AI: it prepares a text, the person pastes it where they want.
"""

from collections.abc import Sequence

from deid_roundtrip.documents import read_register
from deid_roundtrip.folder import Folder, FolderError, fingerprint
from deid_roundtrip.language import say
from deid_roundtrip.masking import (
    LABEL,
    Category,
    Entity,
    Labels,
    Masked,
    canonical_value,
    mask_question,
)

INSTRUCTION = """\
Consigne : ce message contient des étiquettes entre crochets, comme [PERSONNE_1]. Chacune \
remplace un renseignement que je garde pour moi. Dans votre réponse, recopiez-les exactement, \
sans rien ajouter ni enlever entre les crochets. Une lettre après le numéro désigne la même chose, \
écrite autrement : [PERSONNE_1b] est la même personne que [PERSONNE_1]. N'inventez aucune \
étiquette et ne devinez pas ce qu'elles remplacent."""


def read_approved(folder: Folder, document: str) -> str:
    """The text of an approved copy, only if it is still the one that a person approved."""
    copy, approval = folder.approved / f"{document}.txt", read_register(folder).get(document)
    if approval is None or not copy.exists():
        raise FolderError("this copy is not approved")
    if approval["sha256"] != fingerprint(copy):
        raise FolderError("this copy changed since its approval")
    return copy.read_text(encoding="utf-8")


def prepare_question(
    folder: Folder,
    question: str,
    detected: list[Entity],
    documents: Sequence[str] = (),
    by_hand: Sequence[tuple[Category, str]] = (),
    readable: Sequence[tuple[Category, str]] = (),
) -> Masked:
    """The question with the labels of the folder. A price that a copy shows on purpose stays
    readable here too: its label would mean nothing to the AI."""
    table, register = folder.read_table(), read_register(folder)
    shown = {(c, canonical_value(c, passage)) for c, passage in readable}
    for document in documents:
        for name in register.get(document, {}).get("revealed", []):
            if entry := table.labels.get(name):
                shown.add((entry.category, entry.value))
    labels = Labels(table.labels)
    return mask_question(question, labels, detected, by_hand, shown, table.mistakes)


def compose(folder: Folder, question: str, documents: Sequence[str]) -> str:
    """The whole message: the masked question, the instruction, then the copies."""
    copies = [(d, read_approved(folder, d)) for d in documents]
    parts = [question.strip()]
    if any(LABEL.search(text) for text in (question, *(text for _, text in copies))):
        parts.append(say(INSTRUCTION))
    parts += [f"--- {document} ---\n\n{text.strip()}" for document, text in copies]
    return "\n\n".join(filter(None, parts)) + "\n"
