"""A folder on disk, outside the repository: its table and its copies.

    ~/Depersonnalisation/dossier_01/
        table.json                  the real values: never leaves this machine
        to_review/document_1.txt    the copies nobody has approved yet
        approved/document_1.txt     the copies a person has approved
        register.jsonl              one line per approval, without any real value
        restored/answer.md          the answers, with the real values put back

Copies are numbered, because the name of a file often holds the name of a client. Only the owner
of the session can read these files.
"""

import os
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ValidationError

from deid_roundtrip.masking import Entity, LabelEntry, Labels, Masked, mask, restorable, restore
from deid_roundtrip.pdf import NotPdf, read_pdf
from deid_roundtrip.word import NotWord, read_word
from deid_roundtrip.words import plain_characters, plain_markdown

ROOT = Path.home() / "Depersonnalisation"
TEXT_FILES = {".txt", ".md"}
READERS = {".docx": read_word, ".pdf": read_pdf}


class FolderError(Exception):
    """The command cannot go on; the message holds no text from the document."""


class Table(BaseModel):
    documents: dict[str, str] = {}  # "document_1" -> path of the original
    labels: dict[str, LabelEntry] = {}

    def name_of(self, source: str) -> str:
        """The number this original already has, or the next one."""
        for name, path in self.documents.items():
            if path == source:
                return name
        numbers = [int(name.rsplit("_", 1)[1]) for name in self.documents]
        return f"document_{max(numbers, default=0) + 1}"


@dataclass(frozen=True)
class Copy:
    path: Path
    masked: Masked
    left_out: dict[str, int]  # what the file holds besides its text: "images" -> 2


@dataclass(frozen=True)
class Restored:
    path: Path
    count: int  # labels replaced
    left: list[str]  # what looks like a label but is unknown or altered: never guessed


class Folder:
    def __init__(self, name: str) -> None:
        if not re.fullmatch(r"[\w-]+", name):
            raise FolderError("a folder name holds only letters, digits, hyphens and underscores")
        self.path = ROOT / name
        self.table_file = self.path / "table.json"
        self.to_review = self.path / "to_review"
        self.approved = self.path / "approved"
        self.register_file = self.path / "register.jsonl"
        self.restored = self.path / "restored"

    def read_table(self) -> Table:
        if not self.table_file.exists():
            return Table()
        try:
            return Table.model_validate_json(self.table_file.read_text(encoding="utf-8"))
        except (ValidationError, UnicodeDecodeError):  # their message would show real values
            raise FolderError(f"{self.table_file} is damaged: nothing was changed") from None

    def mask_document(self, source: Path, detector: Callable[[str], list[Entity]]) -> Copy:
        """Writes the masked copy and completes the table. The original is only read."""
        text, left_out = read_document(source)
        table = self.read_table()
        original = str(source.resolve())
        name = table.name_of(original)
        path = self.to_review / f"{name}.txt"
        for copy in (path, self.approved / path.name):
            if copy.exists():
                raise FolderError(f"{copy} already exists: delete it to mask this document again")
        masked = mask(text, Labels(table.labels), detector)

        for directory in (ROOT, self.path, self.to_review):
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        # The table first: a copy without its table could never be restored.
        completed = Table(
            documents=table.documents | {name: original}, labels=masked.labels.entries
        )
        write_private(self.table_file, completed.model_dump_json(indent=2))
        write_private(path, masked.text)
        return Copy(path, masked, left_out)

    def restore_answer(self, source: Path) -> Restored:
        """Writes the answer with the real values in a new file. The answer is only read."""
        if not self.table_file.exists():
            raise FolderError(f"{self.path.name} has no table: no document was masked there")
        text = read_text(source)
        path = self.restored / source.name
        if path.exists():
            raise FolderError(f"{path} already exists: delete it, or rename your file")
        labels = Labels(self.read_table().labels)
        count, left = restorable(text, labels)
        if not count:
            found = f"it only holds {', '.join(left)}" if left else "it holds no label"
            raise FolderError(
                f"nothing to restore, {found}; check that {self.path.name} is the right folder"
            )
        self.restored.mkdir(mode=0o700, exist_ok=True)
        write_private(path, restore(text, labels))
        return Restored(path, count, left)


def read_document(source: Path) -> tuple[str, dict[str, int]]:
    """The text to mask, in plain characters, and what was left out of it."""
    left_out: dict[str, int] = {}
    if reader := READERS.get(source.suffix.lower()):
        try:
            text, left_out = reader(source)
        except (NotWord, NotPdf) as error:
            raise FolderError(f"cannot read this file: {error}") from None
        except OSError as error:
            raise FolderError(f"cannot read this file: {error.strerror}") from None
        if not text.strip():
            raise FolderError("this file holds no text")
    else:
        text = read_text(source, TEXT_FILES | READERS.keys())
        if source.suffix.lower() == ".md":
            text = plain_markdown(text)
    return plain_characters(text), left_out


def read_text(source: Path, accepted: set[str] = TEXT_FILES) -> str:
    if source.suffix.lower() not in TEXT_FILES:
        raise FolderError(f"this kind of file is not read yet, only {', '.join(sorted(accepted))}")
    try:
        text = source.read_text(encoding="utf-8-sig")
    except UnicodeDecodeError:
        raise FolderError("this file is not in UTF-8: save it again in that encoding") from None
    except OSError as error:
        raise FolderError(f"cannot read this file: {error.strerror}") from None
    if not text.strip():
        raise FolderError("this file is empty")
    return text


def append_private(file: Path, line: str) -> None:
    descriptor = os.open(file, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(line + "\n")


def write_private(file: Path, content: str) -> None:
    """Writes the whole file or nothing, readable by the owner only."""
    descriptor, temporary = tempfile.mkstemp(dir=file.parent)  # created with mode 600
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(content)
        os.replace(temporary, file)
    except BaseException:
        os.unlink(temporary)
        raise
