"""The commands.

Usage:
    uv run --env-file .env deid mask document.txt --folder dossier_01
"""

import argparse
import sys
from collections import Counter
from pathlib import Path

from pydantic_ai.exceptions import AgentRunError

from deid_roundtrip.folder import Folder, FolderError
from deid_roundtrip.llm_detector import create_masking_agent, llm_detector
from deid_roundtrip.local_model import build_model
from deid_roundtrip.masking import IncompleteMasking, LabelConflict


def mask_command(document: Path, folder: str) -> None:
    detector = llm_detector(create_masking_agent(build_model()))
    print("The local model is reading the document…", file=sys.stderr)
    copy = Folder(folder).mask_document(document, detector)
    counts = Counter(e.category for e in copy.masked.entities)
    detail = ", ".join(f"{category} {n}" for category, n in counts.most_common())
    print(f"Copy to review: {copy.path}")
    print(f"Masked: {counts.total()} passages" + (f" ({detail})" if detail else ""))
    print("Read the copy before giving it to anyone: the tool can miss a value.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="deid", description="De-identify, then restore.")
    commands = parser.add_subparsers(dest="command", required=True)
    masking = commands.add_parser("mask", help="write a masked copy; the original is not modified")
    masking.add_argument("document", type=Path, help="text file (.txt or .md), in UTF-8")
    masking.add_argument(
        "--folder", required=True, help="documents of one folder share their labels: dossier_01"
    )
    args = parser.parse_args(argv)
    try:
        mask_command(args.document, args.folder)
    except (FolderError, IncompleteMasking, LabelConflict) as error:
        raise SystemExit(f"Nothing was written: {error}.") from None
    except AgentRunError as error:  # its message may quote the document: only its name is shown
        raise SystemExit(
            f"Nothing was written: the local model gave no usable answer ({type(error).__name__}). "
            "Is oMLX running, and is the key in .env right?"
        ) from None


if __name__ == "__main__":
    main()
