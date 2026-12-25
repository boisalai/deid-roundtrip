"""Masking score on the annotated fictitious texts.

Each annotated deed has a `deed_NN.annotations.json` file (annotation rules in data/README.md):
the list of strings to mask, as written, with their category. `data/messages.annotations.json`
does the same for short messages (instructions, emails, answers, tool results), and
`data/exam/` for texts written by someone else, which no rule is ever adjusted to.
The score counts the occurrences of these strings in the text:

- recall: share of the occurrences entirely covered by the masking (an occurrence masked in part
  counts as visible); "share left visible" = 1 - recall;
- precision: share of the masked entities that touch an annotated occurrence;
- right category: among these entities, share that carries the annotated category.

Usage:
    uv run python -m deid_roundtrip.evaluation [--detail]
    uv run --env-file .env python -m deid_roundtrip.evaluation --detector llm [--detail]
    uv run --env-file .env python -m deid_roundtrip.evaluation --set messages --detector llm
    uv run --env-file .env python -m deid_roundtrip.evaluation --set exam --detector llm
"""

import argparse
import os
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import get_args

from pydantic import BaseModel

from deid_roundtrip.masking import TEXTUAL, Category, Entity, detect

# Categories the rules can detect, and those an LLM spots.
CATEGORIES: tuple[str, ...] = get_args(Category)
NAME_CATEGORIES = tuple(c for c in CATEGORIES if c in TEXTUAL)
RULE_CATEGORIES = tuple(c for c in CATEGORIES if c not in TEXTUAL)


class Annotation(BaseModel):
    category: Category
    text: str  # as written in the document; spaces and line breaks are interchangeable
    context: str | None = None  # for a string too short: only its occurrences in here count


class Annotations(BaseModel):
    entities: list[Annotation]


class AnnotatedMessage(Annotations):
    name: str
    text: str


class AnnotatedMessages(BaseModel):
    messages: list[AnnotatedMessage]


def literal_pattern(text: str) -> re.Pattern:
    """The string as written, any run of spaces being worth any other (OCR line breaks)."""
    body = r"\s+".join(re.escape(piece) for piece in text.split())
    start = r"(?<![^\W_])" if re.match(r"\w", text) else ""
    end = r"(?![^\W_])" if re.search(r"\w$", text) else ""
    return re.compile(f"{start}{body}{end}")


def occurrences(document: str, annotation: Annotation) -> list[tuple[int, int]]:
    if annotation.context is None:
        return [m.span() for m in literal_pattern(annotation.text).finditer(document)]
    spans = []
    for context in literal_pattern(annotation.context).finditer(document):
        for m in literal_pattern(annotation.text).finditer(document, *context.span()):
            spans.append(m.span())
    return spans


def merge(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Merges the spans that overlap or touch."""
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def expected(document: str, annotations: Annotations) -> list[tuple[int, int, str]]:
    """Occurrences to mask, merged by category ("ROUSSEAU" within "Gilles ROUSSEAU")."""
    by_category: dict[str, list[tuple[int, int]]] = {}
    for a in annotations.entities:
        by_category.setdefault(a.category, []).extend(occurrences(document, a))
    return sorted(
        (start, end, category)
        for category, spans in by_category.items()
        for start, end in merge(spans)
    )


@dataclass
class Score:
    expected: Counter = field(default_factory=Counter)  # by category
    masked: Counter = field(default_factory=Counter)
    detected: int = 0
    correct: int = 0
    right_category: int = 0
    missed: list[str] = field(default_factory=list)
    extra: list[str] = field(default_factory=list)

    def __iadd__(self, other: "Score") -> "Score":
        self.expected += other.expected
        self.masked += other.masked
        self.detected += other.detected
        self.correct += other.correct
        self.right_category += other.right_category
        self.missed += other.missed
        self.extra += other.extra
        return self

    def recall(self, categories: tuple[str, ...] = CATEGORIES) -> float | None:
        total = sum(self.expected[c] for c in categories)
        return sum(self.masked[c] for c in categories) / total if total else None

    def precision(self) -> float | None:
        return self.correct / self.detected if self.detected else None


def score_masking(document: str, annotations: Annotations, entities: list[Entity]) -> Score:
    score = Score()
    covered = merge([(e.start, e.end) for e in entities])
    targets = expected(document, annotations)
    for start, end, category in targets:
        score.expected[category] += 1
        if any(s <= start and end <= e for s, e in covered):
            score.masked[category] += 1
        else:
            score.missed.append(f"{category:<14} {excerpt(document, start, end)}")
    for entity in entities:
        score.detected += 1
        touched = [c for s, e, c in targets if s < entity.end and entity.start < e]
        if touched:
            score.correct += 1
            score.right_category += entity.category in touched
        else:
            passage = excerpt(document, entity.start, entity.end)
            score.extra.append(f"{entity.category:<14} {passage}")
    return score


def excerpt(text: str, start: int, end: int) -> str:
    return " ".join(text[start:end].split())


def load_deeds(folder: Path) -> list[tuple[Path, Annotations]]:
    cases = []
    for file in sorted(folder.glob("deed_*.annotations.json")):
        deed = file.with_name(file.name.removesuffix(".annotations.json") + ".txt")
        cases.append((deed, Annotations.model_validate_json(file.read_text(encoding="utf-8"))))
    return cases


def load_messages(folder: Path) -> list[AnnotatedMessage]:
    file = folder / "messages.annotations.json"
    return AnnotatedMessages.model_validate_json(file.read_text(encoding="utf-8")).messages


def rate(value: float | None) -> str:
    return "—" if value is None else f"{value:.2f}"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Masking score on the annotated texts.")
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument(
        "--set",
        choices=["deeds", "messages", "exam"],
        default="deeds",
        help="deeds, short messages, or texts written by someone else",
    )
    parser.add_argument("--detail", action="store_true", help="list what was missed or extra")
    parser.add_argument(
        "--detector",
        choices=["rules", "llm"],
        default="rules",
        help="rules alone, or rules and the local LLM named in .env",
    )
    args = parser.parse_args(argv)

    if args.set == "deeds":
        cases = [
            (deed.stem, deed.read_text(encoding="utf-8"), annotations)
            for deed, annotations in load_deeds(args.data)
        ]
    else:
        folder = args.data / "exam" if args.set == "exam" else args.data
        cases = [(m.name, m.text, m) for m in load_messages(folder)]
    if not cases:
        raise SystemExit(f"No annotated text in {args.data}/.")
    agent = None
    if args.detector == "llm":
        from deid_roundtrip.llm_detector import create_masking_agent
        from deid_roundtrip.local_model import build_model

        agent = create_masking_agent(build_model())
        print(f"Detector: rules and {os.environ['LLM_MODEL']}, {len(cases)} annotated text(s)")
        agent.run_sync("DOCUMENT FICTIF. Amorce : aucun renseignement.")  # loads the model
    else:
        print(f"Detector: rules, {len(cases)} annotated text(s)")
    width = max(12, *(len(name) + 2 for name, _, _ in cases))
    print(f"\n{'text':<{width}}{'expected':>10}{'masked':>10}{'recall':>8}{'entities':>10}"
          f"{'correct':>9}{'precision':>11}{'time':>9}")  # fmt: skip
    total, rejected, times = Score(), [], []
    for name, text, annotations in cases:
        start = time.perf_counter()
        if agent is None:
            entities = detect(text)
        else:
            from deid_roundtrip.llm_detector import detect_with_llm

            detection = detect_with_llm(text, agent)
            entities = detection.entities
            rejected += [f"{name}  {c:<14} {' '.join(t.split())}" for c, t in detection.rejected]
        times.append(time.perf_counter() - start)
        score = score_masking(text, annotations, entities)
        print(
            f"{name:<{width}}{sum(score.expected.values()):>10}{sum(score.masked.values()):>10}"
            f"{rate(score.recall()):>8}{score.detected:>10}{score.correct:>9}"
            f"{rate(score.precision()):>11}{times[-1]:>7.1f} s"
        )
        score.missed = [f"{name}  {m}" for m in score.missed]
        score.extra = [f"{name}  {m}" for m in score.extra]
        total += score

    print("\nRecall by category:")
    for category in CATEGORIES:
        if total.expected[category]:
            n, m = total.expected[category], total.masked[category]
            print(f"  {category:<15}{m:>4} / {n:<4}{rate(m / n):>6}")
    recall = total.recall()
    print(f"\nRecall, fixed forms and numbers: {rate(total.recall(RULE_CATEGORIES))}")
    print(f"Recall, names and places       : {rate(total.recall(NAME_CATEGORIES))}")
    print(f"Overall recall                 : {rate(recall)}")
    print(f"Precision                      : {rate(total.precision())}")
    if total.correct:
        print(f"Right category                 : {rate(total.right_category / total.correct)}")
    if recall is not None:
        print(f"Share left visible             : {100 * (1 - recall):.1f} %")
    print(f"Average time per text          : {sum(times) / len(times):.1f} s")
    if args.detail:
        print("\nMissed:", *total.missed, sep="\n  ")
        print("\nExtra:", *total.extra, sep="\n  ")
        if agent is not None:
            print("\nLLM strings rejected:", *rejected, sep="\n  ")


if __name__ == "__main__":
    main(sys.argv[1:])
