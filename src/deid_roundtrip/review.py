"""The review of a copy by a person: correct it, then approve it.

The corrections stay in memory until the approval; quitting leaves the copy as it was. Only the
table is completed at once, because another command may use it in the meantime.
"""

import getpass
import hashlib
import json
from datetime import datetime
from pathlib import Path

from deid_roundtrip.folder import Folder, append_private, write_private
from deid_roundtrip.masking import (
    LABEL,
    Category,
    LabelConflict,
    Labels,
    mask_passage,
    reveal,
)

# The other categories identify someone directly: they are never shown.
REVEALABLE = {"PRIX", "LIEU", "DATE"}


class ReviewError(Exception):
    """The correction or the approval is refused; the message holds no real value."""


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
        self.text = self._on_disk = self.file.read_text(encoding="utf-8")
        self.masked: list[str] = []  # labels put by hand
        self.revealed: list[str] = []  # labels whose value is shown

    def mask(self, category: Category, passage: str) -> list[str]:
        """Masks a passage the tool missed; returns the label of each occurrence."""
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
        self.text = result.text
        self._note(self.masked, self.revealed, added)
        return added

    def reveal(self, label: str) -> int:
        """Shows a price, a place or a date, everywhere in the copy; returns the count."""
        name = f"[{label.strip().strip('[]')}]"
        labels = Labels(self.folder.read_table().labels)
        entry = labels.entries.get(name)
        if entry is None or name not in self.text:
            raise ReviewError("this label is not in the copy")
        if entry.category not in REVEALABLE:
            allowed = ", ".join(sorted(REVEALABLE))
            raise ReviewError(f"{entry.category} always stays masked; only {allowed} can be shown")
        before = set(LABEL.findall(self.text))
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
        if not self.file.exists() or self.file.read_text(encoding="utf-8") != self._on_disk:
            raise ReviewError("the file changed during the review: quit and start again")
        self.folder.approved.mkdir(mode=0o700, exist_ok=True)
        line = {
            "document": self.document,
            "approved_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "by": getpass.getuser(),
            "masked": self.masked,
            "revealed": self.revealed,
            "sha256": hashlib.sha256(self.text.encode()).hexdigest(),  # of the approved copy
        }
        append_private(self.folder.register_file, json.dumps(line, ensure_ascii=False))
        approved = self.folder.approved / self.file.name
        write_private(approved, self.text)
        self.file.unlink()
        return approved
