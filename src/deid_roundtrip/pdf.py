"""The text of a PDF that holds text. A scanned page is an image: it is counted, not read.

Read by PDFium, the engine of Chrome (pypdfium2). Another library, pypdf, was tried on the same
files: it altered letters and digits, and an altered number escapes the rules.

As with Word, only the text leaves the file, and what was left out is counted.
"""

from collections import Counter
from pathlib import Path

import pypdfium2.raw as pdfium
from pypdfium2 import PdfDocument, PdfiumError, PdfPage, PdfTextPage

from deid_roundtrip.words import page_break

# PDFium's sign for a hyphen that ends a line. Kept with its line break, as in the scanned deeds:
# the search for a value knows how to join both parts.
HYPHENS = str.maketrans({"\x02": "-\n", "\ufffe": "-\n", "\r": None, "\0": None})
# Not a comment: a link, a field of a form (counted apart), the window of a comment.
NOT_COMMENTS = {pdfium.FPDF_ANNOT_LINK, pdfium.FPDF_ANNOT_WIDGET, pdfium.FPDF_ANNOT_POPUP}


class NotPdf(Exception):
    """The file is not a PDF whose text can be read."""


def _count_annotations(page: PdfPage, counts: Counter) -> None:
    for index in range(pdfium.FPDFPage_GetAnnotCount(page)):
        annotation = pdfium.FPDFPage_GetAnnot(page, index)
        kind = pdfium.FPDFAnnot_GetSubtype(annotation)
        pdfium.FPDFPage_CloseAnnot(annotation)
        if kind == pdfium.FPDF_ANNOT_WIDGET:
            counts["form fields"] += 1
        elif kind not in NOT_COMMENTS:
            counts["comments or marks"] += 1


def _read_page(text: PdfTextPage, counts: Counter) -> str:
    """Character by character: get_text_bounded() can glue a note mark to the next word.

    A raised digit gets a "^" ("m^2", "4 377 219^1"): glued to a number, it would change it.
    """
    pieces: list[str] = []
    size_before = 0.0
    for i in range(text.count_chars()):
        character = chr(pdfium.FPDFText_GetUnicode(text, i))
        size = pdfium.FPDFText_GetFontSize(text, i)
        if character.isdigit() and pieces and pieces[-1].isalnum() and size < 0.9 * size_before:
            pieces.append("^")
        pieces.append(character)
        size_before = size
        # The font does not translate it: it comes out wrong, or not at all.
        counts["unreadable characters"] += pdfium.FPDFText_HasUnicodeMapError(text, i) == 1
    joined = "".join(pieces).encode("utf-16", "surrogatepass").decode("utf-16", "ignore")
    return joined.translate(HYPHENS).strip()


def read_pdf(source: Path) -> tuple[str, dict[str, int]]:
    """The text of the document, page by page, and how many things of each kind were left out."""
    counts: Counter = Counter()
    pages = []
    try:
        with PdfDocument(source) as document:
            counts["embedded files"] = document.count_attachments()
            for page in document:
                pages.append(_read_page(page.get_textpage(), counts))
                images = list(page.get_objects(filter=[pdfium.FPDF_PAGEOBJ_IMAGE]))
                counts["images"] += len(images)
                counts["pages without text, probably scanned"] += bool(images and not pages[-1])
                _count_annotations(page, counts)
    except PdfiumError as error:
        raise NotPdf("damaged, or protected by a password") from error
    if not any(pages):
        raise NotPdf("it holds no text, it is probably scanned: see README.md, scanned PDFs")
    text = ""
    for page in filter(None, pages):
        text += page_break(text, page) + page if text else page
    return text + "\n", dict(+counts)
