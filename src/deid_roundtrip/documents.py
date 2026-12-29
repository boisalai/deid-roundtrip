"""The originals of a folder facing their copies: which ones still match, and what is left to do."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic_ai import Agent

from deid_roundtrip.folder import (
    READERS,
    TEXT_FILES,
    Copy,
    Folder,
    FolderError,
    fingerprint,
    same_name,
    table_lock,
)
from deid_roundtrip.llm_detector import LLMDetection, Renseignements, detect_with_llm
from deid_roundtrip.locations import hidden
from deid_roundtrip.masking import Entity

MAX_FILES = 1000  # beyond, the folder chosen is probably not the right one

State = Literal[
    "review",  # masked, waits for a person
    "changed",  # the original changed since it was masked
    "altered",  # the approved copy changed since its approval
    "none",  # no copy yet
    "untracked",  # approved before the fingerprints were kept: nothing can be said
    "missing",  # the original moved or was deleted
    "match",  # approved, and neither side has changed since
    "unreadable",  # a kind of file that is not read
]
ORDER: tuple[State, ...] = State.__args__  # what needs the person comes first


@dataclass(frozen=True)
class Pair:
    state: State
    original: Path
    document: str | None = None
    copy: Path | None = None


def mask_with_model(
    folder: Folder, source: Path, agent: Agent[None, Renseignements], again: bool = False
) -> tuple[Copy, list[tuple[str, str]]]:
    """Masks with the rules and the local model; also returns what the model saw but that is not
    in the text as written."""
    detections: list[LLMDetection] = []

    def detector(text: str) -> list[Entity]:
        detections.append(detect_with_llm(text, agent))
        return detections[-1].entities

    copy = folder.mask_document(source, detector, again)
    lost = detections[-1].lost()
    folder.keep_lost(copy.path.stem, lost)
    return copy, lost


def files_in(directory: Path) -> list[Path]:
    """Every file, subfolders included; not the hidden ones, nor the locks of Word ("~$…")."""
    files: list[Path] = []
    for parent, names, found in os.walk(directory):
        names[:] = sorted(n for n in names if not hidden(Path(parent, n)))
        files += [Path(parent, n) for n in sorted(found) if not hidden(Path(n))]
        if len(files) > MAX_FILES:
            raise FolderError(f"this folder holds more than {MAX_FILES} files")
    return files


def listed(folder: Folder) -> Path | None:
    """The folder whose every document is shown. For a folder made with the commands, it is the
    one that holds its originals, unless it is one that could not be chosen."""
    table = folder.read_table()
    place = table.place()
    if place and not table.source:
        try:
            folder.check_source(place)
            files_in(place)
        except FolderError:
            return None
    return place


def compare(folder: Folder) -> list[Pair]:
    """Every original of the source folder and every document already masked, with its copy."""
    source = listed(folder)
    files = files_in(source) if source else []
    find_moved_originals(folder, files)
    table, approved = folder.read_table(), folder.approved
    known = {same_name(path): name for name, path in table.documents.items()}
    paths = {same_name(str(f)): f for f in files} | {same_name(p): Path(p) for p in known}
    register = read_register(folder)

    def pair(key: str, path: Path) -> Pair | None:
        name = known.get(key)
        copies = [d / f"{name}.txt" for d in (folder.to_review, approved)] if name else []
        copy = next((c for c in copies if c.exists()), None)
        if not path.exists():
            return Pair("missing", path, name, copy) if copy else None
        if path.suffix.lower() not in TEXT_FILES | READERS.keys():
            return Pair("unreadable", path)
        if copy is None:
            return Pair("none", path, name)
        waiting, approval = copy.parent == folder.to_review, register.get(name, {})
        # The table follows the last masking, even if its copy was deleted: an approved copy answers
        # for the original it was made from.
        mark = table.fingerprints.get(name)
        if mark and not waiting:
            mark = approval.get("original") or mark
        if mark and mark != fingerprint(path):
            state = "changed"
        elif waiting:
            state = "review"
        elif approval.get("sha256") != fingerprint(copy):
            state = "altered"
        else:
            state = "match" if mark else "untracked"
        return Pair(state, path, name, copy)

    pairs = [p for key, path in paths.items() if (p := pair(key, path))]
    return sorted(
        pairs, key=lambda p: (ORDER.index(p.state), same_name(str(p.original)).casefold())
    )


def find_moved_originals(folder: Folder, files: list[Path]) -> None:
    """An original that moved keeps its number: its fingerprint tells where it is now."""
    if all(Path(path).exists() for path in folder.read_table().documents.values()):
        return  # nothing to write, so no lock: looking at a folder creates nothing
    with table_lock():
        table = folder.read_table()
        known = {same_name(path) for path in table.documents.values()}
        moved = {
            mark: name
            for name, mark in table.fingerprints.items()
            if not Path(table.documents[name]).exists()
        }
        if not moved:
            return
        found = False
        for file in files:
            if same_name(str(file)) not in known and (name := moved.pop(fingerprint(file), None)):
                table.documents[name], found = str(file), True
        if found:
            folder.write_table(table)


def read_register(folder: Folder) -> dict[str, dict]:
    """The last approval of each document, as `Review.approve` wrote it."""
    return {line["document"]: line for line in folder.approvals()}
