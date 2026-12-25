"""Annotations and score. Offline."""

from pathlib import Path

import pytest

from deid_roundtrip.evaluation import (
    Annotation,
    Annotations,
    load_deeds,
    load_messages,
    occurrences,
    score_masking,
)
from deid_roundtrip.masking import Entity, detect

DATA = Path(__file__).parent.parent / "data"
DEEDS = load_deeds(DATA)
MESSAGES = load_messages(DATA)


def annotate(*entities: tuple) -> Annotations:
    return Annotations(
        entities=[
            Annotation(category=e[0], text=e[1], context=e[2] if len(e) > 2 else None)
            for e in entities
        ]
    )


def entity(text: str, piece: str, category: str = "LOT") -> Entity:
    start = text.index(piece)
    return Entity(start, start + len(piece), category, "")


# --- The annotations ----------------------------------------------------------------------


def test_eight_annotated_deeds_all_marked_fictitious():
    assert len(DEEDS) == 8
    for deed, _ in DEEDS:
        assert deed.read_text(encoding="utf-8").startswith("DOCUMENT FICTIF")


@pytest.mark.parametrize(("deed", "annotations"), DEEDS, ids=lambda v: getattr(v, "stem", ""))
def test_each_annotation_appears_in_its_deed(deed, annotations):
    text = deed.read_text(encoding="utf-8")
    assert not [a.text for a in annotations.entities if not occurrences(text, a)]


@pytest.mark.parametrize("message", load_messages(DATA / "exam"), ids=lambda m: m.name)
def test_each_annotation_appears_in_its_exam_text(message):
    assert not [a.text for a in message.entities if not occurrences(message.text, a)]


def test_messages_annotated_with_and_without_anything_to_mask():
    assert len(MESSAGES) == len({m.name for m in MESSAGES}) >= 15
    assert any(not m.entities for m in MESSAGES)  # precision is measured too


@pytest.mark.parametrize("message", MESSAGES, ids=lambda m: m.name)
def test_each_annotation_appears_in_its_message(message):
    assert not [a.text for a in message.entities if not occurrences(message.text, a)]


# --- The score ----------------------------------------------------------------------------


def test_partly_masked_occurrence_counts_as_visible():
    text = "Vendu par Gilles ROUSSEAU, lot 4 377 219."
    annotations = annotate(("PERSONNE", "Gilles ROUSSEAU"), ("LOT", "4 377 219"))
    entities = [entity(text, "ROUSSEAU", "PERSONNE"), entity(text, "4 377 219")]

    score = score_masking(text, annotations, entities)

    assert score.masked == {"LOT": 1}
    assert score.recall() == 0.5
    assert score.precision() == 1.0


def test_nested_annotations_are_merged():
    text = "Gilles ROUSSEAU vend ; les époux ROUSSEAU déclarent."
    annotations = annotate(("PERSONNE", "Gilles ROUSSEAU"), ("PERSONNE", "ROUSSEAU"))
    assert score_masking(text, annotations, []).expected == {"PERSONNE": 2}


def test_spaces_and_line_breaks_are_interchangeable():
    text = "devant Me Sylvie\nGRANDMAISON, notaire"
    assert occurrences(text, Annotation(category="PROFESSIONNEL", text="Sylvie GRANDMAISON"))


def test_context_restricts_the_occurrences():
    text = "partie de l'ancien lot 14 du rang 3 ; le 14 mars ; au 1450, boulevard"
    annotation = Annotation(category="LOT", text="14", context="ancien lot 14")
    assert len(occurrences(text, annotation)) == 1
    assert len(occurrences(text, Annotation(category="LOT", text="14"))) == 2


def test_extra_masking_and_wrong_category():
    text = "hypothèque publiée sous le numéro 21 507 336 pour 88 412,57 $"
    annotations = annotate(("INSCRIPTION", "21 507 336"))
    entities = [entity(text, "21 507 336", "NEQ"), entity(text, "88 412,57", "LOT")]

    score = score_masking(text, annotations, entities)

    assert score.recall() == 1.0
    assert score.precision() == 0.5
    assert score.right_category == 0
    assert len(score.extra) == 1


# --- Guard on the rules -------------------------------------------------------------------


def test_rules_do_not_regress():
    """Numbers and dates: all masked. Prices: one known miss. Nothing extra anywhere."""
    numbers = ("LOT", "INSCRIPTION", "MINUTE", "NEQ", "DOSSIER", "DATE")
    for deed, annotations in DEEDS:
        text = deed.read_text(encoding="utf-8")
        score = score_masking(text, annotations, detect(text))
        assert score.recall(numbers) == 1.0, deed.name
        assert score.precision() == 1.0, deed.name
        # Deed 22: a page header cuts the price in two; only the second half is recognized.
        missed_prices = score.expected["PRIX"] - score.masked["PRIX"]
        assert missed_prices == (1 if deed.stem == "deed_22" else 0), deed.name
