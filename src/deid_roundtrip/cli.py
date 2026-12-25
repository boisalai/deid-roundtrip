"""The commands.

Usage:
    uv run --env-file .env deid mask document.txt --folder dossier_01
    uv run deid approve document_1 --folder dossier_01
"""

import argparse
import os
import pydoc
import sys
from collections import Counter
from pathlib import Path
from typing import get_args

from pydantic_ai.exceptions import AgentRunError

from deid_roundtrip.folder import Folder, FolderError
from deid_roundtrip.llm_detector import create_masking_agent, llm_detector
from deid_roundtrip.local_model import build_model
from deid_roundtrip.masking import Category, IncompleteMasking, LabelConflict
from deid_roundtrip.review import Review, ReviewError

REVIEW_HELP = """\
mask CATEGORY passage   mask a passage the tool missed: mask PERSONNE Gilles ROUSSEAU
reveal LABEL            show a price, a place or a date: reveal PRIX_1
show                    read the copy again, with your corrections
approve                 approve the copy as it is now
quit                    leave without approving; your corrections are lost"""


def mask_command(document: Path, folder: str) -> None:
    detector = llm_detector(create_masking_agent(build_model()))
    print("The local model is reading the document…", file=sys.stderr)
    copy = Folder(folder).mask_document(document, detector)
    counts = Counter(e.category for e in copy.masked.entities)
    detail = ", ".join(f"{category} {n}" for category, n in counts.most_common())
    print(f"Copy to review: {copy.path}")
    print(f"Masked: {counts.total()} passages" + (f" ({detail})" if detail else ""))
    print("Read the copy before giving it to anyone: the tool can miss a value.")


def show(text: str) -> None:
    os.environ["LESSHISTFILE"] = "-"  # a name searched in the pager must not stay on disk
    pydoc.pager(text)


def correct(review: Review, command: str) -> None:
    """One correction, typed at the prompt: never in the arguments, which the shell remembers."""
    action, _, rest = command.partition(" ")
    if action == "mask":
        category, _, passage = rest.strip().partition(" ")
        if category.upper() not in get_args(Category) or not passage.strip():
            raise ReviewError(f"mask CATEGORY passage, among {', '.join(get_args(Category))}")
        labels = review.mask(category.upper(), passage)
        print(f"Masked {len(labels)} time(s): {', '.join(dict.fromkeys(labels))}")
    elif action == "reveal" and rest.strip():
        print(f"Shown {review.reveal(rest)} time(s).")
    else:
        print(REVIEW_HELP)


def approve_command(document: str, folder: str) -> None:
    review = Review(Folder(folder), document)
    show(review.text)
    print(REVIEW_HELP)
    while True:
        try:
            command = input(f"{document}> ").strip()
        except (EOFError, KeyboardInterrupt):
            command = "quit"
        try:
            if command == "quit":
                print("Not approved: the copy is as it was.")
                return
            if command == "show":
                show(review.text)
            elif command == "approve":
                print(f"Approved: {review.approve()}")
                print("This is the only file to give. Never give table.json.")
                return
            elif command:
                correct(review, command)
        except ReviewError as error:
            print(f"Refused: {error}.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="deid", description="De-identify, then restore.")
    commands = parser.add_subparsers(dest="command", required=True)
    masking = commands.add_parser("mask", help="write a masked copy; the original is not modified")
    masking.add_argument("document", type=Path, help="text file (.txt or .md), in UTF-8")
    masking.add_argument(
        "--folder", required=True, help="documents of one folder share their labels: dossier_01"
    )
    approval = commands.add_parser("approve", help="read a copy, correct it, then approve it")
    approval.add_argument("document", help="the copy to review: document_1")
    approval.add_argument("--folder", required=True, help="the folder of the copy: dossier_01")
    args = parser.parse_args(argv)
    try:
        if args.command == "mask":
            mask_command(args.document, args.folder)
        else:
            approve_command(args.document, args.folder)
    except ReviewError as error:
        raise SystemExit(f"Nothing to approve: {error}") from None
    except (FolderError, IncompleteMasking, LabelConflict) as error:
        raise SystemExit(f"Nothing was written: {error}.") from None
    except AgentRunError as error:  # its message may quote the document: only its name is shown
        raise SystemExit(
            f"Nothing was written: the local model gave no usable answer ({type(error).__name__}). "
            "Is oMLX running, and is the key in .env right?"
        ) from None


if __name__ == "__main__":
    main()
