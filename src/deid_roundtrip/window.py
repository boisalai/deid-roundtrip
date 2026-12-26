"""The review of a copy in a window: the same corrections and the same approval as `deid approve`.

The page (window.html) shows; `Review` decides. pywebview gives the page to the system's own web
view and opens no network port. The page loads nothing, and its security policy forbids it to: the
real values it shows stay on this machine.
"""

import re
import subprocess
from collections.abc import Callable
from functools import wraps
from pathlib import Path
from threading import RLock

from deid_roundtrip import folder as disk
from deid_roundtrip.folder import Folder, FolderError, read_document
from deid_roundtrip.masking import LABEL, Category, LabelEntry, detect
from deid_roundtrip.review import REVEALABLE, Review, ReviewError
from deid_roundtrip.word import LIST_NUMBERS

PAGE = Path(__file__).with_name("window.html")
TITLE = "Dépersonnaliser"

# The engine speaks English, the page speaks French.
REFUSALS = {
    "this passage is not in the copy": "Ces mots ne sont pas dans la copie, ou sont déjà masqués.",
    "the passage contains a label": "Une partie est déjà masquée. Sélectionne seulement le reste.",
    "the file changed during the review": (
        "La copie a changé sur le disque depuis son ouverture. Rouvre-la avant de l'approuver."
    ),
    "no copy": "Cette copie n'attend plus de vérification.",
}
LEFT_OUT = {
    LIST_NUMBERS: "Numéros de liste remplacés par un tiret",
    "images": "Images non copiées",
    "comments": "Commentaires non copiés",
    "deleted passages": "Passages supprimés non copiés",
    "charts or diagrams": "Graphiques ou schémas non copiés",
    "form fields": "Champs de formulaire non copiés",
    "comments or marks": "Commentaires ou marques non copiés",
    "unreadable characters": "Caractères illisibles",
    "embedded files": "Fichiers joints non copiés",
    "pages without text, probably scanned": "Pages sans texte, sans doute numérisées",
}
# "77, rue des Pins-Gris": a number, then a word. The person can always choose another type.
LOOKS_LIKE_AN_ADDRESS = re.compile(r"\d+\w?,? [^\W\d]")


def answers(action: Callable) -> Callable:
    """One action at a time, although pywebview runs each call in its own thread; a refusal
    becomes a sentence for the page."""

    @wraps(action)
    def run(self: "Bridge", *args: str) -> dict:
        with self._lock:
            try:
                return action(self, *args)
            except (ReviewError, FolderError) as error:
                known = (fr for en, fr in REFUSALS.items() if str(error).startswith(en))
                return {"refused": next(known, f"Refusé : {error}.")}
            finally:
                if self._window:  # closing the window would lose the corrections: it asks first
                    self._window.confirm_close = bool(self._review and self._review.corrected)

    return run


class Bridge:
    """What the page can call. pywebview exposes every public name: the rest starts with "_"."""

    def __init__(self, folder: str | None = None) -> None:
        self._lock = RLock()
        self._window = None
        self._review: Review | None = None
        self._left_out: dict[str, int] = {}
        self._folder = Folder(folder) if folder else self._first_folder()

    @answers
    def start(self) -> dict:
        waiting = self._waiting()
        return self.open(self._folder.path.name, waiting[0]) if waiting else self._view()

    @answers
    def open(self, folder: str, document: str = "") -> dict:
        """Another folder, or another copy. The corrections that were not approved are lost."""
        self._drop_corrections()
        self._folder, self._review = Folder(folder), None
        document = document or next(iter(self._waiting()), "")
        if document:
            self._review = Review(self._folder, document)
            self._left_out = self._read_left_out()
        return self._view()

    @answers
    def look(self, passage: str) -> dict:
        """How often these words are still readable, and the type they seem to have."""
        return {"count": self._open().count(passage), "category": suggest(passage)}

    @answers
    def mask(self, category: Category, passage: str) -> dict:
        labels = self._open().mask(category, passage)
        return self._view() | {"changed": [name.strip("[]") for name in labels]}

    @answers
    def reveal(self, label: str) -> dict:
        self._open().reveal(label)
        return self._view()

    @answers
    def hide(self, label: str) -> dict:
        labels = self._open().hide(label)
        return self._view() | {"changed": [name.strip("[]") for name in labels]}

    @answers
    def undo(self) -> dict:
        self._open().undo()
        return self._view()

    @answers
    def approve(self) -> dict:
        document = self._open().document
        self._open().approve()
        self._review = None
        return self._view() | {"approved_now": document}

    @answers
    def open_original(self) -> dict:
        original = self._original()
        if not original or not original.exists():
            return {"refused": "L'original n'est plus à sa place. Il a été déplacé ou supprimé."}
        subprocess.run(["open", str(original)], check=False)
        return {}

    @answers
    def show_approved(self) -> dict:
        subprocess.run(["open", str(self._folder.approved)], check=False)
        return {}

    def _drop_corrections(self) -> None:
        while self._review and self._review.corrected:
            self._review.undo()

    def _open(self) -> Review:
        if self._review is None:
            raise ReviewError("no copy is open")
        return self._review

    @staticmethod
    def _names() -> list[str]:
        return sorted(p.parent.name for p in disk.ROOT.glob("*/table.json"))

    def _first_folder(self) -> Folder:
        """The first folder with a copy to review, or the first one, or an empty new one."""
        folders = [Folder(name) for name in self._names()]
        waiting = [f for f in folders if any(f.to_review.glob("document_*.txt"))]
        return next(iter(waiting or folders), Folder("dossier_01"))

    def _waiting(self) -> list[str]:
        return documents_in(self._folder.to_review)

    def _original(self) -> Path | None:
        path = self._folder.read_table().documents.get(self._open().document)
        return Path(path) if path else None

    def _read_left_out(self) -> dict[str, int]:
        """What the original holds besides its text: the copy cannot show it."""
        original = self._original()
        if not original or not original.exists():
            return {}
        try:
            return {LEFT_OUT.get(k, k): n for k, n in read_document(original)[1].items() if n}
        except FolderError:
            return {}

    def _view(self) -> dict:
        """All that the page shows."""
        view = {
            "folders": self._names(),
            "folder": self._folder.path.name,
            "waiting": self._waiting(),
            "approved": documents_in(self._folder.approved),
            "document": None,
        }
        if not self._review:
            return view
        original, labels = self._original(), self._folder.read_table().labels
        return view | {
            "document": self._review.document,
            "original": original.name if original and original.exists() else None,
            "left_out": self._left_out,
            "corrected": self._review.corrected,
            "lines": [pieces(line, labels) for line in self._review.text.split("\n")],
            "values": values(LABEL.findall(self._review.text), labels),
            "readable": values(self._review.revealed, labels),
        }


def suggest(passage: str) -> Category:
    """The type to offer first for words that the tool missed."""
    passage = passage.strip()
    for found in detect(passage):
        if (found.start, found.end) == (0, len(passage)):
            return found.category
    if LOOKS_LIKE_AN_ADDRESS.match(passage):
        return "ADRESSE"
    return "PERSONNE" if passage[:1].isupper() else "NUMERO"


def documents_in(directory: Path) -> list[str]:
    names = (p.stem for p in directory.glob("document_*.txt"))
    return sorted(names, key=lambda name: (len(name), name))  # document_2 before document_10


def pieces(line: str, labels: dict[str, LabelEntry]) -> list[str | dict]:
    """A line of the copy, cut around its labels, each one with the real value it stands for."""
    result, position = [], 0
    for m in LABEL.finditer(line):
        if entry := labels.get(m.group()):
            result += [
                line[position : m.start()],
                {"label": m.group()[1:-1], "value": entry.surface, "group": group(m.group())},
            ]
            position = m.end()
    return [piece for piece in [*result, line[position:]] if piece]


def group(label: str) -> str:
    """[PRIX_1] and [PRIX_1b] are two forms of PRIX_1."""
    return label.strip("[]").rstrip("abcdefghijklmnopqrstuvwxyz")


def values(names: list[str], labels: dict[str, LabelEntry]) -> list[dict]:
    """One line per value, in order of appearance, with every way it is written."""
    found: dict[str, dict] = {}
    for name in names:
        if entry := labels.get(name):
            line = found.setdefault(
                group(name),
                {
                    "group": group(name),
                    "category": entry.category,
                    "count": 0,
                    "forms": [],
                    "label": name[1:-1],
                    "can_be_shown": entry.category in REVEALABLE,
                },
            )
            line["count"] += 1
            if entry.surface not in line["forms"]:
                line["forms"].append(entry.surface)
    return list(found.values())


def show_window(folder: str | None = None) -> None:
    import webview  # here, so that the other commands do not load the system's interface

    bridge = Bridge(folder)
    bridge._window = webview.create_window(
        TITLE,
        html=PAGE.read_text(encoding="utf-8"),
        js_api=bridge,
        width=1360,
        height=860,
        min_size=(1120, 640),
        text_select=True,
        background_color="#f8f4ec",
        localization={
            "global.quitConfirmation": "Tes corrections ne sont pas approuvées. Les abandonner ?",
            "global.quit": "Abandonner",
            "global.cancel": "Continuer la vérification",
            "cocoa.menu.about": "À propos de",
            "cocoa.menu.view": "Présentation",
            "cocoa.menu.edit": "Édition",
            "cocoa.menu.hide": "Masquer",
            "cocoa.menu.hideOthers": "Masquer les autres",
            "cocoa.menu.showAll": "Tout afficher",
            "cocoa.menu.quit": "Quitter",
            "cocoa.menu.fullscreen": "Plein écran",
            "cocoa.menu.cut": "Couper",
            "cocoa.menu.copy": "Copier",
            "cocoa.menu.paste": "Coller",
            "cocoa.menu.selectAll": "Tout sélectionner",
        },
    )
    webview.start()  # private mode, no HTTP server: both are pywebview's defaults
    bridge._drop_corrections()
