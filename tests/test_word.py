"""Reading a Word file. Offline: each .docx is built here, none is kept in the repository."""

import zipfile

import pytest
from pydantic_ai.models.test import TestModel

from deid_roundtrip import cli, folder
from deid_roundtrip.masking import detect
from deid_roundtrip.word import NotWord, read_word
from deid_roundtrip.words import plain_characters

NAMESPACES = (
    'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
    'xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"'
)


def p(*texts: str, properties: str = "") -> str:
    """A paragraph, one run per text: Word cuts a name in several runs."""
    runs = "".join(f'<w:r><w:t xml:space="preserve">{t}</w:t></w:r>' for t in texts)
    return f"<w:p><w:pPr>{properties}</w:pPr>{runs}</w:p>"


@pytest.fixture
def word(tmp_path):
    def build(body: str, name: str = "deed.docx", namespaces: str = NAMESPACES, **parts: str):
        file = tmp_path / name
        with zipfile.ZipFile(file, "w") as archive:
            xml = f"<w:document {namespaces}><w:body>{body}</w:body></w:document>"
            archive.writestr("word/document.xml", xml)
            for part, content in parts.items():
                archive.writestr(f"word/{part}.xml", f"<w:x {namespaces}>{content}</w:x>")
            archive.writestr("docProps/core.xml", "<x><creator>Gilles ROUSSEAU</creator></x>")
        return file

    return build


def test_paragraphs_whatever_the_runs(word):
    file = word(p("Gil", "les ROUS", "SEAU vend") + p("") + p("le lot 4 377 219."))
    assert read_word(file) == ("Gilles ROUSSEAU vend\n\nle lot 4 377 219.\n", {})


def test_tables_in_the_order_of_the_document(word):
    cell = "<w:tc><w:tcPr/>{}</w:tc>"
    rows = [("Prix", "345 000 $"), ("Dépôt", "5 000 $")]
    table = "".join(f"<w:tr>{''.join(cell.format(p(c)) for c in row)}</w:tr>" for row in rows)
    text, _ = read_word(word(p("Avant") + f"<w:tbl><w:tblPr/>{table}</w:tbl>" + p("Après")))
    assert text == "Avant\n\nPrix | 345 000 $\n\nDépôt | 5 000 $\n\nAprès\n"


def test_text_wrapped_in_links_controls_and_insertions(word):
    body = (
        f"<w:sdt><w:sdtPr/><w:sdtContent>{p('Anne DUBOIS')}</w:sdtContent></w:sdt>"
        "<w:p><w:hyperlink><w:r><w:t>notaire@exemple.ca</w:t></w:r></w:hyperlink>"
        "<w:ins><w:r><w:t xml:space='preserve"
        "'> ajouté</w:t></w:r></w:ins></w:p>"
    )
    assert read_word(word(body))[0] == "Anne DUBOIS\n\nnotaire@exemple.ca ajouté\n"


def test_headers_footers_and_notes(word):
    reference = "<w:p><w:r><w:t>Vente</w:t></w:r><w:r><w:footnoteReference w:id='2'/></w:r></w:p>"
    file = word(
        reference,
        header1=p("Minute 7 204"),
        header2=p("Minute 7 204"),  # one per section, often identical
        footer1=p("Page 1"),
        footnotes=f"<w:footnote w:type='separator' w:id='0'>{p('x')}</w:footnote>"
        f"<w:footnote w:id='2'>{p('Voir Anne DUBOIS.')}</w:footnote>",
    )
    assert read_word(file)[0] == (
        "En-tête : Minute 7 204\n\nVente[^2]\n\n[^2]: Voir Anne DUBOIS.\n\nPied de page : Page 1\n"
    )


def test_a_text_box_is_read_once(word):
    box = f"<w:txbxContent>{p('Encadré : Anne DUBOIS')}</w:txbxContent>"
    body = (
        "<w:p><w:r><w:t>Avant</w:t></w:r><w:r><mc:AlternateContent>"
        f"<mc:Choice>{box}</mc:Choice><mc:Fallback>{box}</mc:Fallback>"
        "</mc:AlternateContent></w:r></w:p>"
    )
    assert read_word(word(body))[0] == "Avant\n\nEncadré : Anne DUBOIS\n"


def test_what_nobody_sees_is_left_out_and_counted(word):
    body = (
        p("Prix : ", "300 000 $")
        + "<w:p><w:del><w:r><w:delText>Prix caché de Rolande BEAUDRY</w:delText></w:r></w:del>"
        "<w:r><w:instrText>AUTHOR ROUSSEAU</w:instrText></w:r><w:r><pic:pic/></w:r></w:p>"
    )
    comments = f"<w:comment w:id='1' w:author='Gilles ROUSSEAU'>{p('À revoir')}</w:comment>"
    text, left_out = read_word(word(body, comments=comments))
    assert text == "Prix : 300 000 $\n"
    assert left_out == {"deleted passages": 1, "images": 1, "comments": 1}


def test_list_numbers_become_dashes(word):
    direct = "<w:numPr><w:ilvl w:val='0'/><w:numId w:val='{}'/></w:numPr>"
    styles = (
        f"<w:style w:styleId='Clause'><w:pPr>{direct.format(3)}</w:pPr></w:style>"
        "<w:style w:styleId='SousClause'><w:basedOn w:val='Clause'/></w:style>"
        "<w:style w:styleId='Normal'/>"
    )
    body = (
        p("un", properties=direct.format(1))
        + p("deux", properties="<w:pStyle w:val='SousClause'/>")
        + p("trois", properties="<w:pStyle w:val='Clause'/>" + direct.format(0))  # turned off
        + p("quatre", properties="<w:pStyle w:val='Normal'/>")
    )
    text, left_out = read_word(word(body, styles=styles))
    assert text == "- un\n\n- deux\n\ntrois\n\nquatre\n"
    assert left_out == {"list numbers, shown as a dash": 2}


def test_small_cases_that_glue_or_litter_the_text(word):
    empty = "<w:tbl><w:tr><w:tc><w:p/></w:tc><w:tc><w:p/></w:tc></w:tr></w:tbl>"
    tab = "<w:p><w:r><w:t>Lot</w:t><w:ptab/><w:t>4 377 219</w:t></w:r></w:p>"
    text, left_out = read_word(word(empty + tab + "<w:altChunk/>"))
    assert text == "Lot\t4 377 219\n"
    assert left_out == {"embedded files": 1}


def test_a_damaged_file_is_refused(word):
    file = word(p("Gilles ROUSSEAU " * 200))
    content = bytearray(file.read_bytes())
    content[60:90] = b"\xff" * 30
    file.write_bytes(content)
    with pytest.raises(NotWord, match="damaged"):
        read_word(file)


def test_the_strict_variant_of_the_format(word):
    strict = 'xmlns:w="http://purl.oclc.org/ooxml/wordprocessingml/main"'
    assert read_word(word(p("Vente"), namespaces=strict))[0] == "Vente\n"


def test_other_files_are_refused(tmp_path):
    (tmp_path / "old.docx").write_bytes(b"\xd0\xcf\x11\xe0 old format, or a password")
    with zipfile.ZipFile(tmp_path / "sheet.docx", "w") as archive:
        archive.writestr("xl/workbook.xml", "<x/>")
    for name, message in {"old.docx": "damaged", "sheet.docx": "no Word document"}.items():
        with pytest.raises(NotWord, match=message):
            read_word(tmp_path / name)


# --- Characters that Word inserts ---------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("Tél. 418\u00a0555\u20110142", "TELEPHONE"),
        ("dossier 155\u201114\u2011000231\u2011265", "DOSSIER"),
        ("Lévis G6V\u202f0Z1", "CODE_POSTAL"),
        ("nota\u00adire@exemple.ca", "COURRIEL"),
    ],
)
def test_no_break_characters_do_not_hide_a_number(text, category):
    assert [e.category for e in detect(plain_characters(text))] == [category]


# --- The command --------------------------------------------------------------------------


def test_mask_a_word_file(word, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    output = {"renseignements": [{"categorie": "PERSONNE", "texte": "Gilles ROUSSEAU"}]}
    monkeypatch.setattr(cli, "build_model", lambda: TestModel(custom_output_args=output))
    body = p("Gilles\u00a0ROUS", "SEAU, 418\u00a0555-0142") + "<w:p><w:r><pic:pic/></w:r></w:p>"
    file = word(body, name="Vente Rousseau.docx")
    before = file.read_bytes()

    cli.main(["mask", str(file), "--folder", "dossier_01"])

    copy = folder.ROOT / "dossier_01/to_review/document_1.txt"
    assert copy.read_text(encoding="utf-8") == "[PERSONNE_1], [TELEPHONE_1]\n"
    assert file.read_bytes() == before
    shown = capsys.readouterr().out
    assert "Not copied from the Word file: images (1)" in shown and "ousseau" not in shown


def test_a_text_file_gets_plain_characters_too(tmp_path, monkeypatch):
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    source = tmp_path / "note.txt"
    source.write_text("Joindre le 418\u00a0555\u20110142.", encoding="utf-8")
    copy = folder.Folder("dossier_01").mask_document(source, detect)
    assert copy.masked.text == "Joindre le [TELEPHONE_1]." and copy.left_out == {}
