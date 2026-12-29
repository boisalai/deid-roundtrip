"""A folder on disk, outside the repository: its table and its copies.

    ~/Depersonnalisation/dossier_01/
        table.json                  the real values: never leaves this machine
        to_review/document_1.txt    the copies nobody has approved yet
        approved/document_1.txt     the copies a person has approved
        register.jsonl              one line per approval, without any real value
        restored/answer.md          the answers, with the real values put back

The approved copies can go to another folder that the person chose, never the rest.

Copies are numbered, because the name of a file often holds the name of a client. Only the owner
of the session can read these files.
"""

import hashlib
import json
import os
import re
import tempfile
import time
import unicodedata
from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from itertools import count
from pathlib import Path
from threading import RLock

from pydantic import BaseModel, ValidationError

from deid_roundtrip.locations import watcher
from deid_roundtrip.masking import (
    Entity,
    LabelEntry,
    Labels,
    Masked,
    mask,
    mask_again,
    restorable,
    restore,
)
from deid_roundtrip.pdf import NotPdf, read_pdf
from deid_roundtrip.system import lock_file
from deid_roundtrip.word import NotWord, read_word
from deid_roundtrip.words import plain_characters, plain_markdown

ROOT = Path.home() / "Depersonnalisation"
FOLDER_NAME = re.compile(r"[\w-]+")
TEXT_FILES = {".txt", ".md"}
READERS = {".docx": read_word, ".pdf": read_pdf}

# One action at a time in the window, where a document can be masked while a person corrects another
# one. It says nothing to the other programs: see `table_lock`.
TABLE_LOCK = RLock()
LOCK_WAIT = 10.0  # seconds; the others only write, which takes far less
_locked: list[int] = []  # the file that `table_lock` holds, while it does


class FolderError(Exception):
    """The command cannot go on; the message holds no text from the document."""


class FolderBusy(FolderError):
    """Another program is writing in the folders: nothing was changed, and it can be tried again."""


@contextmanager
def table_lock() -> Iterator[None]:
    """Taken to read a table, complete it and write it, by one program at a time: the window and a
    command would otherwise erase each other's labels. Never held while the model reads."""
    with TABLE_LOCK:
        if _locked:  # already taken, by the action that calls this one
            yield
            return
        ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(ROOT / ".lock", os.O_RDWR | os.O_CREAT, 0o600)  # stays empty
        try:
            limit = time.monotonic() + LOCK_WAIT
            while not lock_file(descriptor):
                if time.monotonic() > limit:
                    raise FolderBusy("another window or command is writing in the folders")
                time.sleep(0.02)
            _locked.append(descriptor)
            try:
                yield
            finally:
                _locked.clear()
        finally:
            os.close(descriptor)


class Table(BaseModel):
    documents: dict[str, str] = {}  # "document_1" -> path of the original
    labels: dict[str, LabelEntry] = {}
    fingerprints: dict[str, str] = {}  # "document_1" -> SHA-256 of the original, once masked
    lost: dict[str, list[tuple[str, str]]] = {}  # seen by the model, not found in the text
    source: str | None = None  # the folder of the originals
    copies: str | None = None  # where the approved copies go, if not in this folder
    given: list[str] = []  # labels that went to an AI in a question: they stay in the table
    mistakes: list[str] = []  # names masked by mistake: no longer looked for in new documents

    def name_of(self, source: str) -> str:
        """The number this original already has, or the next one."""
        for name, path in self.documents.items():
            if same_name(path) == same_name(source):
                return name
        numbers = [int(name.rsplit("_", 1)[1]) for name in self.documents]
        return f"document_{max(numbers, default=0) + 1}"

    def place(self) -> Path | None:
        """The folder chosen for the originals. The commands choose none: then the one that holds
        them all, if one of them is directly in it."""
        if self.source:
            return Path(self.source)
        places = {Path(original).parent for original in self.documents.values()}
        return next((p for p in places if all(p in (q, *q.parents) for q in places)), None)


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
        if not FOLDER_NAME.fullmatch(name):
            raise FolderError("a folder name holds only letters, digits, hyphens and underscores")
        self.path = ROOT / name
        self.table_file = self.path / "table.json"
        self.to_review = self.path / "to_review"
        self.register_file = self.path / "register.jsonl"
        self.restored = self.path / "restored"

    @property
    def approved(self) -> Path:
        copies = self.read_table().copies
        return Path(copies) / self.path.name if copies else self.path / "approved"

    def check_own_place(self) -> None:
        """Before a new real value is written: nothing may send this folder elsewhere, nor the
        place where a link in it leads. What is already there can still be read."""
        for name in ("", "to_review", "approved", "restored"):
            if service := watcher((self.path / name).resolve()):
                raise FolderError(
                    f"real values cannot be kept in {self.path}: {service} would send them "
                    "elsewhere; stop that first"
                )

    def read_table(self) -> Table:
        if not self.table_file.exists():
            return Table()
        try:
            return Table.model_validate_json(self.table_file.read_text(encoding="utf-8"))
        except (ValidationError, UnicodeDecodeError):  # their message would show real values
            raise FolderError(f"{self.table_file} is damaged: nothing was changed") from None

    def write_table(self, table: Table) -> None:
        for directory in (ROOT, self.path):
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        write_private(self.table_file, table.model_dump_json(indent=2))

    def mask_document(
        self, source: Path, detector: Callable[[str], list[Entity]], again: bool = False
    ) -> Copy:
        """Writes the masked copy and completes the table. The original is only read.

        With `again`, the new copy replaces the one to review; an approved one stays where it is
        until the new one is approved.
        """
        self.check_own_place()
        original = str(source.resolve())
        if not again:
            self._refuse_second_copy(original)
        mark = fingerprint(source)
        text, left_out = read_document(source)
        found = detector(text)  # it can take a minute: the table is only read afterwards
        with table_lock():
            if not again:
                self._refuse_second_copy(original)
            table = self.read_table()
            name = table.name_of(original)
            masked = mask(text, Labels(table.labels), lambda _: found, table.mistakes)
            masked = mask_again(masked, self.masked_by_hand(name))
            table.documents[name], table.fingerprints[name] = original, mark
            table.labels = masked.labels.entries
            table.lost.pop(name, None)
            # The table first: a copy without its table could never be restored.
            self.write_table(table)
            self.to_review.mkdir(mode=0o700, exist_ok=True)
            path = self.to_review / f"{name}.txt"
            write_private(path, masked.text)
        return Copy(path, masked, left_out)

    def approvals(self) -> list[dict]:
        """The lines of the register, as `Review.approve` wrote them. A damaged one is no approval:
        it is left aside, and its copy is then to be made again."""
        if not self.register_file.exists():
            return []
        found = []
        for line in self.register_file.read_bytes().splitlines():
            with suppress(ValueError):  # not JSON, or not UTF-8
                approval = json.loads(line)
                if isinstance(approval, dict) and {"document", "sha256"} <= approval.keys():
                    found.append(approval)
        return found

    def masked_by_hand(self, document: str) -> list[str]:
        """The labels a person put in this document, over all its approvals, but not the values
        they made readable since."""
        labels: dict[str, None] = {}
        for line in self.approvals():
            if line["document"] == document:
                labels |= dict.fromkeys(line.get("masked", []))
                for name in line.get("revealed", []):
                    labels.pop(name, None)
        return list(labels)

    def _refuse_second_copy(self, original: str) -> None:
        name = self.read_table().name_of(original)
        for copy in (self.to_review / f"{name}.txt", self.approved / f"{name}.txt"):
            if copy.exists():
                raise FolderError(f"{copy} already exists: delete it to mask this document again")

    def keep_lost(self, name: str, lost: list[tuple[str, str]]) -> None:
        """What the model saw but the code did not find: the person who reviews must look."""
        with table_lock():
            table = self.read_table()
            table.lost[name] = lost
            self.write_table(table)

    def check_source(self, directory: Path) -> Path:
        """The folder of the originals: it is only read, but it must hold no copy nor table."""
        directory = directory.resolve()
        if not directory.is_dir():
            raise FolderError("this folder does not exist")
        root, approved = ROOT.resolve(), self.approved.resolve()
        dossier = root / directory.relative_to(root).parts[0] if root in directory.parents else None
        if (
            directory in (root, *root.parents, approved, *approved.parents)
            or approved in directory.parents
            or (dossier and (dossier / "table.json").exists())
        ):
            raise FolderError("this folder holds copies or tables")
        return directory

    def set_source(self, directory: Path) -> None:
        directory = self.check_source(directory)
        self.check_own_place()
        with table_lock():
            table = self.read_table()
            table.source = str(directory)
            self.write_table(table)

    def discard(self) -> None:
        """Forgets a folder in which nothing was masked: its table only holds two places. As soon
        as it holds a document or a label, it stays."""
        with table_lock():
            table, approved = self.read_table(), self.approved
            if not self.table_file.exists() or table.documents or table.labels:
                return
            self.table_file.unlink()
            for directory in (approved, self.path):  # only if they are empty
                with suppress(OSError):
                    directory.rmdir()

    def check_copies(self, directory: Path) -> Path | None:
        """Where the approved copies may go; None for their usual place, in this folder."""
        directory, root, own = directory.resolve(), ROOT.resolve(), self.path.resolve()
        if directory in (root, own) or own in directory.parents:
            return None
        if root in directory.parents:
            raise FolderError("this place belongs to another folder")
        if not directory.is_dir():
            raise FolderError("this folder does not exist")
        # The copies go one level lower. That folder can be there already, watched or a link.
        copies = (directory / self.path.name).resolve()
        if root in (copies, *copies.parents):
            raise FolderError("this place belongs to another folder")
        if service := watcher(directory) or watcher(copies):
            raise FolderError(f"{service} watches this place")
        if source := self.read_table().source:
            source = Path(source).resolve()
            if copies == source or source in copies.parents or copies in source.parents:
                raise FolderError("the copies cannot be among the originals")
        return directory

    def set_copies(self, directory: Path) -> None:
        """The approved copies go to a folder of that place that bears the name of this one, since
        every folder has its own "document_1". Those already approved move there."""
        chosen = self.check_copies(directory)
        with table_lock():
            table = self.read_table()
            before = self.approved
            table.copies = str(chosen) if chosen else None
            after = chosen / self.path.name if chosen else self.path / "approved"
            if after == before:
                return
            moving = sorted(before.glob("document_*.txt"))
            if any((after / copy.name).exists() for copy in moving):
                raise FolderError("this place already holds copies with the same names")
            after.mkdir(mode=0o700, exist_ok=True)
            for copy in moving:
                write_private(after / copy.name, copy.read_text(encoding="utf-8"))
            self.write_table(table)
            for copy in moving:
                copy.unlink()

    def restore_answer(self, source: Path) -> Restored:
        """Writes the answer with the real values in a new file. The answer is only read."""
        if not self.table_file.exists():
            raise FolderError(f"{self.path.name} has no table: no document was masked there")
        return self.restore_text(read_text(source), source.name)

    def restore_text(self, text: str, name: str | None = None) -> Restored:
        """The same for an answer that was pasted: it gets the next number, "answer_1.md"."""
        self.check_own_place()
        with table_lock():
            return self._restore_text(text, name)

    def _restore_text(self, text: str, name: str | None) -> Restored:
        if name is None:
            numbers = (n for n in count(1) if not (self.restored / f"answer_{n}.md").exists())
            name = f"answer_{next(numbers)}.md"
        path = self.restored / name
        if path.exists():
            raise FolderError(f"{path} already exists: delete it, or rename your file")
        labels = Labels(self.read_table().labels)
        found, left = restorable(text, labels)
        if not found:
            holds = f"it only holds {', '.join(left)}" if left else "it holds no label"
            raise FolderError(
                f"nothing to restore, {holds}; check that {self.path.name} is the right folder"
            )
        self.restored.mkdir(mode=0o700, exist_ok=True)
        write_private(path, restore(text, labels))
        return Restored(path, found, left)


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


def fingerprint(file: Path) -> str:
    """What tells that a file has not changed since it was masked."""
    try:
        with file.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()
    except OSError as error:
        raise FolderError(f"cannot read this file: {error.strerror}") from None


def same_name(path: str) -> str:
    """A system can write "é" as one character or as two: it is the same file."""
    return unicodedata.normalize("NFC", path)


def append_private(file: Path, line: str) -> None:
    """One more line, never glued to a last one that was cut."""
    cut = file.exists() and file.read_bytes()[-1:] not in (b"", b"\n")
    descriptor = os.open(file, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        stream.write("\n" * cut + line + "\n")


def write_private(file: Path, content: str) -> None:
    """Writes the whole file or nothing, readable by the owner only."""
    descriptor, temporary = tempfile.mkstemp(dir=file.parent)  # created with mode 600
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
        os.replace(temporary, file)
    except BaseException:
        os.unlink(temporary)
        raise
