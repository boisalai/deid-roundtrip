"""What the person chose for the window, and what was measured of each local model."""

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

from deid_roundtrip import folder
from deid_roundtrip.folder import write_private


@dataclass(frozen=True)
class Measure:
    """On our fictitious texts: values found, seconds per text."""

    title: str
    note: str  # in French, see language.py
    found: int
    expected: int
    names_found: int
    names_expected: int
    seconds: int
    texts: int  # how many were read in 100 seconds, one at a time


# 2026-12-25, rules and model together, on the messages and the exam texts. The best one first.
# Any change to the prompt or to the rules makes these figures old: see tests/test_models.py.
MEASURES = {
    "Qwen4-35B-A3B-oQ4e-mtp": Measure(
        "Qwen4 35B", "Recommandé : le plus complet et le plus rapide", 155, 155, 77, 77, 2, 33
    ),
    "mlx-community--Qwen3.8-27B-4bit": Measure(
        "Qwen3.8 27B", "Précis, mais lent", 67, 68, 28, 29, 13, 8
    ),
    "mlx-community--Qwen3-VL-30B-A3B-Instruct-4bit": Measure(
        "Qwen3-VL 30B", "Rapide, mais 2 textes sur 24 ont échoué", 92, 95, 51, 54, 4, 22
    ),
    "mlx-community--Inkling-2-Mini-oQ4e-mtp": Measure(
        "Inkling 2 Mini",
        "Rien manqué, mais trop lent pour un long document",
        *(15, 15, 7, 7, 60, 2),
    ),
    "mlx-community--Ministral-3-14B-Instruct-2512-4bit": Measure(
        "Ministral 3 14B",
        "De Mistral : rapide, mais 8 noms ou lieux manqués",
        *(105, 115, 55, 63, 4, 26),
    ),
}


class Settings(BaseModel):
    model: str | None = None  # None: the one of LLM_MODEL
    language: Literal["fr", "en"] = "fr"


def settings_file() -> Path:
    return folder.ROOT / "settings.json"


def read_settings() -> Settings:
    """A missing or damaged file only means that nothing was chosen."""
    try:
        return Settings.model_validate_json(settings_file().read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, ValidationError):
        return Settings()


def write_settings(settings: Settings) -> None:
    folder.ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    write_private(settings_file(), settings.model_dump_json(indent=2))


def title(name: str) -> str:
    """ "mlx-community--Qwen3.8-27B-4bit" is long: the publisher says nothing to the reader."""
    return MEASURES[name].title if name in MEASURES else name.rpartition("--")[2]


def by_merit(names: list[str]) -> list[str]:
    """The measured ones first, in the order of MEASURES, then the others by name."""
    order = {name: i for i, name in enumerate(MEASURES)}
    return sorted(names, key=lambda n: (order.get(n, len(order)), title(n).lower()))
