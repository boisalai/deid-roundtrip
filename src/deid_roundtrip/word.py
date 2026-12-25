"""The text of a Word file (.docx). Only the text leaves the file, never the file itself.

A Word file keeps much that nobody sees on the page: author, comments, deleted passages. The copy
is therefore a plain text, and what was left out is counted, so that the reader knows.

A .docx is a zip of XML parts. Tags are compared without their namespace, which differs between
the two variants of the format (transitional and strict).
"""

import re
import zipfile
import zlib
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from xml.etree import ElementTree
from xml.etree.ElementTree import Element

# Settings, codes of the fields, deleted passages, and the second version of a shape kept for
# old versions of Word.
SKIPPED = {
    "pPr", "rPr", "tblPr", "tblGrid", "trPr", "tcPr", "sectPr", "sdtPr", "instrText",
    "del", "moveFrom", "delText", "Fallback",
}  # fmt: skip
LEFT_OUT = {
    "comment": "comments",
    "del": "deleted passages",
    "moveFrom": "deleted passages",
    "pic": "images",
    "imagedata": "images",
    "OLEObject": "embedded files",
    "altChunk": "embedded files",
    "chart": "charts or diagrams",
    "relIds": "charts or diagrams",
}
LIST_NUMBERS = "list numbers, shown as a dash"
BREAKS = {"tab": "\t", "ptab": "\t", "br": "\n", "cr": "\n", "noBreakHyphen": "-"}


class NotWord(Exception):
    """The file is not a readable .docx."""


def tag(element: Element) -> str:
    return element.tag.rsplit("}", 1)[-1] if isinstance(element.tag, str) else ""


def attribute(element: Element, name: str) -> str:
    return next((v for k, v in element.attrib.items() if k.rsplit("}", 1)[-1] == name), "")


def _inline(element: Element, boxes: list[Element]) -> str:
    """Text of a paragraph; the text boxes anchored in it are set aside, to be read after it."""
    pieces = []
    for child in element:
        name = tag(child)
        if name in SKIPPED:
            continue
        if name == "txbxContent":
            boxes.append(child)
        elif name == "t":
            pieces.append(child.text or "")
        elif name in BREAKS:
            pieces.append(BREAKS[name])
        elif name == "footnoteReference":
            pieces.append(f"[^{attribute(child, 'id')}]")
        elif name == "endnoteReference":
            pieces.append(f"[^e{attribute(child, 'id')}]")
        else:
            pieces.append(_inline(child, boxes))
    return "".join(pieces)


def _child(element: Element | None, name: str) -> Element | None:
    return next((c for c in element if tag(c) == name), None) if element is not None else None


def _numbered_styles(styles: Element | None) -> set[str]:
    """Styles that number their paragraphs, by themselves or through the style they extend."""
    parents, numbered = {}, set()
    for style in styles if styles is not None else ():
        name = attribute(style, "styleId")
        if (based := _child(style, "basedOn")) is not None:
            parents[name] = attribute(based, "val")
        if _child(_child(style, "pPr"), "numPr") is not None:
            numbered.add(name)
    for _ in range(10):  # a chain of styles is short
        numbered |= {name for name, parent in parents.items() if parent in numbered}
    return numbered


def _is_numbered(paragraph: Element, styles: set[str]) -> bool:
    """Does Word compute a number or a bullet for it? That sign is not in the text."""
    properties = _child(paragraph, "pPr")
    numbering = _child(properties, "numPr")
    if (number := _child(numbering, "numId")) is not None:
        return attribute(number, "val") != "0"
    style = _child(properties, "pStyle")
    return style is not None and attribute(style, "val") in styles


def _lines(container: Element, styles: set[str]) -> Iterator[str]:
    """Paragraphs and table rows, in the order of the document."""
    for child in container:
        name = tag(child)
        if name in SKIPPED:
            continue
        if name == "p":
            boxes: list[Element] = []
            text = _inline(child, boxes)
            yield f"- {text}" if text.strip() and _is_numbered(child, styles) else text
            for box in boxes:
                yield from _lines(box, styles)
        elif name == "tr":
            cells = [" ".join(filter(None, _lines(cell, styles))) for cell in _cells(child)]
            yield " | ".join(cells) if any(cell.strip() for cell in cells) else ""
        else:  # table, content control, inserted block…
            yield from _lines(child, styles)


def _cells(row: Element) -> Iterator[Element]:
    for child in row:
        if tag(child) == "tc":
            yield child
        elif tag(child) not in SKIPPED:  # a cell inside a content control
            yield from _cells(child)


def _notes(root: Element, prefix: str, styles: set[str]) -> Iterator[str]:
    for note in root:
        if attribute(note, "type") in ("", "normal"):  # the others are separators
            text = " ".join(line.strip() for line in _lines(note, styles) if line.strip())
            yield f"[^{prefix}{attribute(note, 'id')}]: {text}"


def _count_left_out(root: Element, counts: Counter, styles: set[str]) -> None:
    for child in root:
        name = tag(child)
        if name in ("Fallback", "pPr", "rPr", "trPr"):  # a copy, or the mark of a paragraph
            continue
        if name in LEFT_OUT:
            counts[LEFT_OUT[name]] += 1
        elif name == "p" and _is_numbered(child, styles) and _inline(child, []).strip():
            counts[LIST_NUMBERS] += 1
        if name not in ("del", "moveFrom", "comment"):
            _count_left_out(child, counts, styles)


def read_word(source: Path) -> tuple[str, dict[str, int]]:
    """The text of the document, and how many things of each kind were left out."""
    try:
        with zipfile.ZipFile(source) as archive:
            parts = {
                name.removeprefix("word/"): ElementTree.fromstring(archive.read(name))
                for name in sorted(archive.namelist())
                if re.fullmatch(
                    r"word/(document|header\d*|footer\d*|footnotes|endnotes|comments|styles)\.xml",
                    name,
                )
            }
    except (
        zipfile.BadZipFile,
        zlib.error,
        EOFError,
        ElementTree.ParseError,
        RuntimeError,
    ) as error:
        raise NotWord("damaged, protected by a password, or in the old .doc format") from error
    if "document.xml" not in parts:
        raise NotWord("it holds no Word document")

    styles = _numbered_styles(parts.pop("styles.xml", None))
    counts: Counter = Counter()
    for root in parts.values():
        _count_left_out(root, counts, styles)

    def repeated(kind: str) -> list[str]:
        """Headers or footers: one part per section, often identical."""
        texts = (
            "\n".join(line for line in _lines(root, styles) if line.strip())
            for name, root in parts.items()
            if name.startswith(kind)
        )
        return [text for text in dict.fromkeys(texts) if text]

    body = "\n\n".join(line for line in _lines(parts["document.xml"], styles) if line.strip())
    notes = [
        note
        for name, prefix in (("footnotes.xml", ""), ("endnotes.xml", "e"))
        if name in parts
        for note in _notes(parts[name], prefix, styles)
    ]
    # The titles are in French, like the documents.
    sections = [
        *(f"En-tête : {text}" for text in repeated("header")),
        body,
        *notes,
        *(f"Pied de page : {text}" for text in repeated("footer")),
    ]
    return "\n\n".join(s for s in sections if s.strip()) + "\n", dict(counts)
