"""The commands.

Usage:
    uv run --env-file .env deid mask document.pdf --folder dossier_01
    uv run deid approve document_1 --folder dossier_01
    uv run --env-file .env deid window                # everything, in a window
    uv run deid app                                   # an icon that opens this window
    uv run deid restore answer.md --folder dossier_01
"""

import argparse
import os
import pydoc
import sys
from collections import Counter
from pathlib import Path
from typing import get_args

from pydantic_ai.exceptions import AgentRunError

from deid_roundtrip import __version__
from deid_roundtrip.app import AppError, build_app
from deid_roundtrip.documents import mask_with_model
from deid_roundtrip.folder import Folder, FolderBusy, FolderError
from deid_roundtrip.llm_detector import create_masking_agent
from deid_roundtrip.local_model import TextTooLong, build_model, lacks_memory
from deid_roundtrip.masking import LABEL, Category, IncompleteMasking, LabelConflict
from deid_roundtrip.review import Review, ReviewError
from deid_roundtrip.window import show_window

REVIEW_HELP = """\
mask CATEGORY passage   mask a passage the tool missed: mask PERSONNE Gilles ROUSSEAU
reveal LABEL            show a price, a place or a date: reveal PRIX_1
show                    read the copy again, with your corrections
approve                 approve the copy as it is now
quit                    leave without approving; your corrections are lost"""


def mask_command(document: Path, folder: str) -> None:
    agent = create_masking_agent(build_model())
    print("The local model is reading the document…", file=sys.stderr)
    copy, lost = mask_with_model(Folder(folder), document, agent)
    counts = Counter(n[1:].rpartition("_")[0] for n in LABEL.findall(copy.masked.text))
    detail = ", ".join(f"{category} {n}" for category, n in counts.most_common())
    print(f"Copy to review: {copy.path}")
    print(f"Masked: {counts.total()} passages" + (f" ({detail})" if detail else ""))
    if copy.left_out:
        kinds = (f"{kind} ({n})" for kind, n in sorted(copy.left_out.items()))
        print(f"Not copied from the file: {', '.join(kinds)}")
    if lost:  # counted, never shown: the value may still be readable in the copy
        kinds = (f"{category} {n}" for category, n in Counter(c for c, _ in lost).most_common())
        print(f"Seen by the model but not found in the text, look for them: {', '.join(kinds)}")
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
        except (ReviewError, FolderBusy) as error:  # the corrections are kept
            print(f"Refused: {error}.")


def restore_command(answer: Path, folder: str) -> None:
    result = Folder(folder).restore_answer(answer)
    print(f"Restored: {result.path}")
    print(f"Labels replaced: {result.count}")
    if result.left:
        print(f"Left as they are, unknown or altered: {', '.join(result.left)}")
    print("This file holds the real values: never give it to an AI.")


WHERE = {
    "darwin": "Open it from Spotlight or the Finder; drag it to the Dock to keep it there.",
    "win32": "Find it in the Start menu; right-click to pin it to the taskbar.",
}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="deid", description="De-identify, then restore.")
    parser.add_argument("--version", action="version", version=f"deid {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    masking = commands.add_parser("mask", help="write a masked copy; the original is not modified")
    masking.add_argument(
        "document", type=Path, help="Word file (.docx), PDF with text, or text file (.txt, .md)"
    )
    masking.add_argument(
        "--folder", required=True, help="documents of one folder share their labels: dossier_01"
    )
    approval = commands.add_parser("approve", help="read a copy, correct it, then approve it")
    approval.add_argument("document", help="the copy to review: document_1")
    approval.add_argument("--folder", required=True, help="the folder of the copy: dossier_01")
    window = commands.add_parser("window", help="read, correct and approve the copies in a window")
    window.add_argument("--folder", help="the folder to open first")
    commands.add_parser("app", help="make an icon that opens the window")
    restoring = commands.add_parser("restore", help="put the real values back in an answer")
    restoring.add_argument("answer", type=Path, help="the answer of the AI, in a text file")
    restoring.add_argument("--folder", required=True, help="the folder of the copy: dossier_01")
    args = parser.parse_args(argv)
    try:
        if args.command == "mask":
            mask_command(args.document, args.folder)
        elif args.command == "approve":
            approve_command(args.document, args.folder)
        elif args.command == "window":
            show_window(args.folder)
        elif args.command == "app":
            print(f"Made: {build_app()}")
            print(WHERE.get(sys.platform, "Find it in the applications menu."))
        else:
            restore_command(args.answer, args.folder)
    except AppError as error:
        raise SystemExit(f"No app was made: {error}.") from None
    except ReviewError as error:
        raise SystemExit(f"Nothing to approve: {error}") from None
    except (FolderError, IncompleteMasking, LabelConflict) as error:
        raise SystemExit(f"Nothing was written: {error}.") from None
    except TextTooLong:
        raise SystemExit(
            "Nothing was written: the text is too long for the memory of the model. "
            "Raise the context length in Ollama, then try again."
        ) from None
    except AgentRunError as error:  # its message may quote the document: only its name is shown
        if lacks_memory(error):
            raise SystemExit(
                "Nothing was written: not enough free memory for this model. "
                "Close other apps, or choose a smaller model, then try again."
            ) from None
        raise SystemExit(
            f"Nothing was written: the local model gave no usable answer ({type(error).__name__}). "
            "Is the server of the model running (oMLX or Ollama), and is .env right?"
        ) from None


if __name__ == "__main__":
    main()
