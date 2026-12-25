"""Reading a PDF that holds text. Offline: each PDF is built here, none is in the repository."""

import pytest
from pydantic_ai.models.test import TestModel

from deid_roundtrip import cli, folder
from deid_roundtrip.pdf import NotPdf, read_pdf

IMAGE = b"q 500 0 0 700 50 50 cm /Im1 Do Q"


def lines(*texts: str) -> bytes:
    """One line of the page per text. "^1" draws a small raised 1."""
    shown = []
    for text in texts:
        text = text.replace("(", r"\(").replace(")", r"\)")
        for digit in "123":
            text = text.replace(f"^{digit}", f") Tj /F1 7 Tf 5 Ts ({digit}) Tj 0 Ts /F1 12 Tf (")
        shown.append(f"({text}) Tj 0 -16 Td")
    return f"BT /F1 12 Tf 72 720 Td {' '.join(shown)} ET".encode("cp1252")


@pytest.fixture
def pdf(tmp_path):
    def build(*pages: bytes, annotations: str = "", name: str = "deed.pdf"):
        kids = " ".join(f"{10 + 2 * i} 0 R" for i in range(len(pages)))
        objects = {
            1: b"<< /Type /Catalog /Pages 2 0 R >>",
            2: f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
            3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            4: b"<< /Type /XObject /Subtype /Image /Width 1 /Height 1 /BitsPerComponent 8 "
            b"/ColorSpace /DeviceGray /Length 1 >>\nstream\n0\nendstream",
        }
        for i, content in enumerate(pages):
            objects[10 + 2 * i] = (
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {11 + 2 * i} 0 R "
                "/Resources << /Font << /F1 3 0 R >> /XObject << /Im1 4 0 R >> >> "
                f"/Annots [{annotations}] >>"
            ).encode()
            stream = f"<< /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream"
            objects[11 + 2 * i] = stream
        data, places = b"%PDF-1.4\n", {}
        for number, body in objects.items():
            places[number] = len(data)
            data += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
        table = b"".join(b"%d 1\n%010d 00000 n \n" % entry for entry in places.items())
        end = b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"
        file = tmp_path / name
        file.write_bytes(data + b"xref\n" + table + end % (max(objects) + 1, len(data)))
        return file

    return build


def test_text_page_by_page(pdf):
    file = pdf(lines("Gilles ROUSSEAU vend", "le lot 4 377 219."), lines("Fait à Québec."))
    text = "Gilles ROUSSEAU vend\nle lot 4 377 219.\n\nFait à Québec.\n"
    assert read_pdf(file) == (text, {})


def test_a_page_can_end_in_the_middle_of_a_sentence(pdf):
    file = pdf(lines("publié sous le numéro"), lines("28 117 406."))
    assert read_pdf(file)[0] == "publié sous le numéro\n28 117 406.\n"


def test_a_hyphen_at_the_end_of_a_line_is_kept(pdf):
    assert (
        read_pdf(pdf(lines("Anne TREMBLAY-", "AUCLAIR vend")))[0]
        == "Anne TREMBLAY-\nAUCLAIR vend\n"
    )


def test_the_mark_of_a_note_does_not_change_a_number(pdf):
    text, _ = read_pdf(pdf(lines("le lot 4 377 219^1, 22 m^2, Anne DUBOIS^3")))
    # PDFium also adds a line break after a raised digit: harmless, the digit stays apart.
    assert text.replace("\n", "") == "le lot 4 377 219^1, 22 m^2, Anne DUBOIS^3"


def test_what_is_not_text_is_counted(pdf):
    rect = "/Rect [10 10 50 50]"
    annotations = (
        f"<< /Type /Annot /Subtype /Text {rect} /Contents (Voir ROUSSEAU) >> "
        f"<< /Type /Annot /Subtype /Widget /FT /Tx /T (nom) /V (ROUSSEAU) {rect} >> "
        f"<< /Type /Annot /Subtype /Link {rect} >>"
    )
    text, left_out = read_pdf(pdf(lines("Vente"), annotations=annotations))
    assert text == "Vente\n"
    assert left_out == {"comments or marks": 1, "form fields": 1}


def test_scanned_pages(pdf):
    text, left_out = read_pdf(pdf(lines("Vente"), IMAGE))
    assert text == "Vente\n"
    assert left_out == {"images": 1, "pages without text, probably scanned": 1}
    with pytest.raises(NotPdf, match="probably scanned"):
        read_pdf(pdf(IMAGE))


def test_other_files_are_refused(tmp_path):
    (tmp_path / "deed.pdf").write_bytes(b"not a PDF")
    with pytest.raises(NotPdf, match="damaged"):
        read_pdf(tmp_path / "deed.pdf")


def test_mask_a_pdf(pdf, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    names = ["Anne TREMBLAY-", "Gilles ROUSSEAU", "Rolande BEAUDRY"]  # the last one: not there
    output = {"renseignements": [{"categorie": "PERSONNE", "texte": n} for n in names]}
    monkeypatch.setattr(cli, "build_model", lambda: TestModel(custom_output_args=output))
    file = pdf(lines("Note^1", "1Anne TREMBLAY-", "AUCLAIR et Gilles ROUSSEAU^2"), IMAGE)
    before = file.read_bytes()

    cli.main(["mask", str(file), "--folder", "dossier_01"])

    copy = folder.ROOT / "dossier_01/to_review/document_1.txt"
    assert copy.read_text(encoding="utf-8") == "Note^1\n1[PERSONNE_1] et [PERSONNE_2]^2\n"
    assert file.read_bytes() == before
    shown = capsys.readouterr().out
    assert "images (1), pages without text, probably scanned (1)" in shown
    assert "not found in the text, look for them: PERSONNE 1" in shown and "BEAUDRY" not in shown
