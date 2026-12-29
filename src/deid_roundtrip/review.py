"""The review of a copy by a person: correct it, then approve it.

The corrections stay in memory until the approval; quitting leaves the copy as it was. Only the
table is completed at once, because another command may use it in the meantime.
"""

import getpass
import hashlib
import json
from datetime import datetime
from pathlib import Path

from deid_roundtrip.folder import Folder, append_private, table_lock, write_private
from deid_roundtrip.masking import (
    LABEL,
    Category,
    LabelConflict,
    Labels,
    group,
    mask_passage,
    reveal,
)
from deid_roundtrip.words import composed

# The other categories identify someone directly: they are never shown.
REVEALABLE = {"PRIX", "LIEU", "DATE"}
# What the model can take for a name by mistake. Shown only if the person confirms it. Addresses
# and numbers have no way out: a wrong click would give away too much.
MISTAKABLE = {"PERSONNE", "PROFESSIONNEL", "SOCIETE"}


class ReviewError(Exception):
    """The correction or the approval is refused; the message holds no real value."""


def count_passage(text: str, passage: str) -> int:
    try:
        return len(mask_passage(text, Labels(), "NUMERO", passage).entities)
    except LabelConflict:
        return 0


class Review:
    def __init__(self, folder: Folder, document: str) -> None:
        waiting = sorted(p.stem for p in folder.to_review.glob("document_*.txt"))
        if not waiting:
            raise ReviewError(
                f"no copy is waiting in {folder.path.name}. Mask a document first: "
                f"uv run --env-file .env deid mask document.txt --folder {folder.path.name}"
            )
        if document not in waiting:
            raise ReviewError(f"no copy with this name (waiting: {', '.join(waiting)})")
        self.folder = folder
        self.document = document
        self.file = folder.to_review / f"{document}.txt"
        self._on_disk = self.file.read_text(encoding="utf-8")
        self.text = composed(self._on_disk)
        self.masked: list[str] = []  # labels put by hand
        self.revealed: list[str] = []  # labels whose value is shown
        # The state before each correction, and the labels that correction added to the table.
        self._history: list[tuple[str, list[str], list[str], list[str]]] = []
        # What the labels put by hand stood for: another program can take them out of the table.
        self._meaning: dict[str, tuple[str, str]] = {}

    @property
    def corrected(self) -> bool:
        return bool(self._history)

    def count(self, passage: str) -> int:
        """How many times `mask` would mask this passage; nothing changes."""
        return count_passage(self.text, passage)

    def mask(self, category: Category, passage: str) -> list[str]:
        """Masks a passage the tool missed; returns the label of each occurrence."""
        return self._mask(category, [passage])

    def hide(self, label: str) -> list[str]:
        """Masks again a value that `reveal` had shown, in all its forms. For a name, that is every
        way to write it that was shown: "Gilles Rousseau" and "Rousseau"."""
        entries = self.folder.read_table().labels
        name = f"[{label.strip().strip('[]')}]"
        if name not in self.revealed:
            raise ReviewError("this value is not shown")
        shown = entries[name]
        forms = {
            entries[n].surface
            for n in self.revealed
            if (entries[n].category, entries[n].value) == (shown.category, shown.value)
            or (shown.category in MISTAKABLE and group(n) == group(name))
        }
        # The longest first: "300 000 $" is also inside "TROIS CENT MILLE DOLLARS (300 000 $)".
        return self._mask(shown.category, sorted(forms, key=len, reverse=True))

    def undo(self) -> None:
        """Takes back the last correction. The labels it had added leave the table, or the folder
        would go on masking these words, unless a copy or a question to an AI uses them."""
        if not self._history:
            raise ReviewError("there is nothing to undo")
        with table_lock():
            self._undo()

    def _undo(self) -> None:
        self.text, self.masked, self.revealed, added = self._history.pop()
        if not added:
            return
        copies = [*self.folder.to_review.glob("*.txt"), *self.folder.approved.glob("*.txt")]
        used = {label for c in copies for label in LABEL.findall(c.read_text(encoding="utf-8"))}
        table = self.folder.read_table()
        for name in set(added) - used - set(table.given):
            table.labels.pop(name, None)
        write_private(self.folder.table_file, table.model_dump_json(indent=2))

    def _mask(self, category: Category, passages: list[str]) -> list[str]:
        self.folder.check_own_place()
        with table_lock():
            return self._mask_all(category, passages)

    def _mask_all(self, category: Category, passages: list[str]) -> list[str]:
        before = (self.text, [*self.masked], [*self.revealed])
        known = set(self.folder.read_table().labels)
        added: list[str] = []
        try:
            for passage in passages:
                added += self._mask_one(category, passage)
        except ReviewError:  # all of it or nothing
            self.text, self.masked, self.revealed = before
            raise
        new = [n for n in self.folder.read_table().labels if n not in known]
        self._history.append((*before, new))
        return added

    def _mask_one(self, category: Category, passage: str) -> list[str]:
        table = self.folder.read_table()
        try:
            result = mask_passage(self.text, Labels(table.labels), category, passage)
        except LabelConflict as error:
            raise ReviewError(str(error)) from None
        if not result.entities:
            raise ReviewError("this passage is not in the copy")
        added = [
            result.labels.add(e.category, e.value, self.text[e.start : e.end])
            for e in result.entities
        ]
        table.labels = result.labels.entries
        write_private(self.folder.table_file, table.model_dump_json(indent=2))
        self._meaning |= {n: (table.labels[n].category, table.labels[n].value) for n in added}
        self.text = result.text
        self._note(self.masked, self.revealed, added)
        return added

    def reveal(self, label: str, mistake: bool = False) -> int:
        """Shows a price, a place or a date, everywhere in the copy; returns the count. With
        `mistake`, a name too: the person confirmed that it should never have been masked."""
        name = f"[{label.strip().strip('[]')}]"
        labels = Labels(self.folder.read_table().labels)
        entry = labels.entries.get(name)
        if entry is None or name not in self.text:
            raise ReviewError("this label is not in the copy")
        if entry.category in MISTAKABLE and not mistake:
            raise ReviewError("a name is only shown in the window, once confirmed as a mistake")
        if entry.category not in REVEALABLE | MISTAKABLE:
            allowed = ", ".join(sorted(REVEALABLE))
            raise ReviewError(f"{entry.category} always stays masked; only {allowed} can be shown")
        before = set(LABEL.findall(self.text))
        self._history.append((self.text, [*self.masked], [*self.revealed], []))
        self.text, count = reveal(self.text, labels, name)
        self._note(self.revealed, self.masked, sorted(before - set(LABEL.findall(self.text))))
        return count

    @staticmethod
    def _note(added_to: list[str], removed_from: list[str], names: list[str]) -> None:
        """Keeps the final state only: a label shown, then masked again, is no longer shown."""
        for name in names:
            if name in removed_from:
                removed_from.remove(name)
            if name not in added_to:
                added_to.append(name)

    def approve(self) -> Path:
        """One line in the register, then the copy moves to the approved ones."""
        self.folder.check_own_place()
        with table_lock():
            return self._approve()

    def _approve(self) -> Path:
        if not self.file.exists() or self.file.read_text(encoding="utf-8") != self._on_disk:
            raise ReviewError("the file changed during the review: quit and start again")
        table = self.folder.read_table()
        for name in set(self._meaning) & {*LABEL.findall(self.text), *self.revealed}:
            entry = table.labels.get(name)
            if entry is None or (entry.category, entry.value) != self._meaning[name]:
                raise ReviewError("the table changed during the review: quit and start again")
        if table.copies:
            self.folder.check_copies(Path(table.copies))  # Git or a cloud may watch it since
        directory = self.folder.approved
        directory.mkdir(mode=0o700, exist_ok=True)
        line = {
            "document": self.document,
            "approved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "by": getpass.getuser(),
            "original": table.fingerprints.get(self.document),  # SHA-256, when it was masked
            "masked": self.masked,
            "revealed": self.revealed,
            "sha256": hashlib.sha256(self.text.encode()).hexdigest(),  # of the approved copy
        }
        append_private(self.folder.register_file, json.dumps(line, ensure_ascii=False))
        self._forget_mistakes()
        approved = directory / self.file.name
        write_private(approved, self.text)
        self.file.unlink()
        return approved

    def _forget_mistakes(self) -> None:
        """The folder no longer looks for the names shown here, or each new document would mask
        them again. The label stays in the table: its number never goes to someone else. If a
        copy approved later still masks that name, the folder looks for it again."""
        table = self.folder.read_table()
        shown = {n for n in self.revealed if table.labels[n].category in MISTAKABLE}
        mistakes = sorted({*table.mistakes, *shown} - set(LABEL.findall(self.text)))
        if mistakes != table.mistakes:
            table.mistakes = mistakes
            self.folder.write_table(table)
