"""The window: which documents still match their copy, the review of each copy, and what goes to an
AI and comes back.

The page (folder page/) shows; `Folder`, `compare` and `Review` decide. pywebview gives the page to
the system's own web view and opens no network port. The page loads nothing, and its security
policy forbids it to: the real values it shows stay on this machine.
"""

import json
import os
import re
import sys
import unicodedata
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from contextlib import suppress
from dataclasses import asdict
from functools import wraps
from itertools import chain, count
from pathlib import Path

from pydantic_ai.exceptions import (
    AgentRunError,
    ModelAuthenticationError,
    ModelNotFoundError,
    UnexpectedModelBehavior,
)

from deid_roundtrip import __version__, locations
from deid_roundtrip import folder as disk
from deid_roundtrip.documents import compare, files_in, listed, mask_with_model
from deid_roundtrip.exchange import INSTRUCTION, compose, prepare_question
from deid_roundtrip.folder import (
    TABLE_LOCK,
    Folder,
    FolderError,
    Table,
    read_document,
    same_name,
    table_lock,
)
from deid_roundtrip.language import ENGLISH, say
from deid_roundtrip.llm_detector import LLMDetection, create_masking_agent, detect_with_llm
from deid_roundtrip.local_model import (
    NotEnoughMemory,
    ServerError,
    TextTooLong,
    build_model,
    lacks_memory,
    list_models,
)
from deid_roundtrip.masking import (
    LABEL,
    LABEL_TO_RESTORE,
    Category,
    IncompleteMasking,
    LabelConflict,
    LabelEntry,
    Labels,
    detect,
    group,
    label_in,
    restorable,
    restore,
)
from deid_roundtrip.models import (
    MEASURES,
    Settings,
    by_merit,
    read_settings,
    title,
    write_settings,
)
from deid_roundtrip.review import MISTAKABLE, REVEALABLE, Review, ReviewError, count_passage
from deid_roundtrip.system import (
    SystemRefusal,
    check_web_view,
    open_path,
    show_file,
    to_clipboard,
)
from deid_roundtrip.word import LIST_NUMBERS
from deid_roundtrip.words import plain_characters

PAGE = Path(__file__).with_name("page")
TITLE = "Dépersonnaliser"

# The engine speaks to the Terminal, in English; the window has its own sentences, in French here
# and in English in page/english.json. A few words are enough to tell; the first line that fits
# counts.
REFUSALS = {
    # review
    "this passage is not in the copy": "Ces mots ne sont pas dans la copie, ou sont déjà masqués.",
    "the passage contains a label": "Une partie est déjà masquée. Sélectionnez seulement le reste.",
    "the file changed during the review": (
        "La copie a changé sur le disque depuis son ouverture. Rouvrez-la avant de l'approuver."
    ),
    "no copy": "Cette copie n'attend plus de vérification.",
    # masking
    "this file holds no text": "Aucun texte dans ce fichier.",
    "this file is empty": "Ce fichier est vide.",
    "this file is not in UTF-8": "Ce fichier n'est pas en UTF-8. Enregistrez-le dans ce format.",
    "cannot read this file: it holds no text": (
        "Ce PDF ne contient que des images. Lisez-le d'abord avec ocr-pdf."
    ),
    "cannot read this file": "Ce fichier est abîmé, protégé, ou dans un vieux format.",
    "the text already contains": "Ce document contient déjà une étiquette. Rien n'a été écrit.",
    "a value of category": "Une valeur repérée restait lisible. Rien n'a été écrit.",
    "a spelled-out number": "Un numéro écrit en lettres restait lisible. Rien n'a été écrit.",
    "LLM_MODEL is not set": (
        "Le modèle local n'est pas réglé. Vérifiez le fichier .env, puis rouvrez l'outil "
        "par son icône, ou par : uv run --env-file .env deid window"
    ),
    "Refused: the detector": "Refusé : le modèle doit tourner sur cet ordinateur.",
    "the local server refuses the key": (
        "La clé du serveur manque ou a changé. Vérifiez le fichier .env, puis rouvrez l'outil "
        "par son icône, ou par : uv run --env-file .env deid window"
    ),
    "the local server does not answer": (
        "Le serveur du modèle ne répond pas. Ouvrez oMLX ou Ollama, puis actualisez."
    ),
    # question and answer
    "no label ": "Cette question contient une étiquette qui n'existe pas dans ce dossier.",
    "this copy is not approved": "Cette copie n'est pas approuvée.",
    "this copy changed since": "Cette copie a changé depuis son approbation. Refaites-la d'abord.",
    "nothing to restore": "Aucune étiquette de ce dossier dans cette réponse.",
    "is not on this server": "Ce modèle n'est plus sur le serveur. Choisissez-en un autre.",
    # the system
    "the clipboard is not available": "Le presse-papiers ne répond pas. Recommencez.",
    "nothing here can open this": "Aucune application n'a pu ouvrir cet élément.",
    # folders
    "already exists: delete it": "Ce document a déjà une copie.",
    "another window or command": (
        "Une autre fenêtre ou une commande écrit dans vos dossiers. Réessayez dans un instant."
    ),
    "the table changed during the review": (
        "Une autre fenêtre ou une commande a changé la table de ce dossier. Annulez vos "
        "corrections, puis refaites-les."
    ),
    "is damaged": "La table de ce dossier est abîmée. Rien n'a été changé.",
    "a folder name holds only": "Seulement des lettres, des chiffres et des tirets, sans espace.",
    "this folder does not exist": "Ce dossier n'existe pas ou plus.",
    "this folder holds more than": (
        "Ce dossier contient plus de 1 000 fichiers. Choisissez un dossier plus précis."
    ),
    "this folder holds copies or tables": (
        "Cet endroit contient des copies ou des tables. Choisissez celui de vos documents "
        "d'origine."
    ),
    "real values cannot be kept in": (
        "Refusé : ce que garde l'outil, dont les vraies valeurs, serait envoyé ailleurs. iCloud, "
        "un autre nuage, Syncthing ou Git suit le dossier Depersonnalisation. Arrêtez ce suivi, "
        "puis recommencez."
    ),
    "iCloud watches": "Refusé : iCloud enverrait les copies chez Apple.",
    "a cloud watches": "Refusé : ce dossier est copié dans un nuage.",
    "Syncthing watches": "Refusé : Syncthing enverrait les copies sur un autre appareil.",
    "Git watches": "Refusé : Git suit ce dossier, et un commit pourrait publier les copies.",
    "this place belongs to another": "Refusé : cet endroit appartient à un autre dossier.",
    "the copies cannot be among": "Refusé : les copies ne vont pas parmi les originaux.",
    "this place already holds copies": "Refusé : cet endroit contient déjà des copies du même nom.",
}
MODEL_TROUBLES = {
    NotEnoughMemory: (
        "Il n'y a pas assez de mémoire libre pour ce modèle. Fermez d'autres applications, ou "
        "choisissez un modèle plus petit, puis recommencez."
    ),
    TextTooLong: (
        "Ce texte est trop long pour la mémoire du modèle. Dans Ollama, augmentez la longueur du "
        "contexte, puis recommencez."
    ),
    ModelNotFoundError: "Ce modèle n'est plus sur le serveur. Choisissez-en un autre.",
    ModelAuthenticationError: REFUSALS["the local server refuses the key"],
    UnexpectedModelBehavior: (
        "Le modèle a donné une réponse inutilisable. Recommencez, ou choisissez un autre modèle."
    ),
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


WATCHERS = {
    locations.ICLOUD: "iCloud",
    locations.CLOUD: "un nuage",
    locations.SYNCTHING: "Syncthing",
    locations.GIT: "Git",
}
PLACES = {
    "home": "Départ",
    "documents": "Documents",
    "desktop": "Bureau",
    "downloads": "Téléchargements",
}
# pywebview has the English one.
FRENCH_MENU = {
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
}
KINDS = {".docx": "Word", ".pdf": "PDF", ".txt": "texte", ".md": "texte"}


def sentence(error: BaseException) -> str:
    if isinstance(error, AgentRunError):  # its message may quote the document
        kind = NotEnoughMemory if lacks_memory(error) else type(error)
        kinds = (french for known, french in MODEL_TROUBLES.items() if issubclass(kind, known))
        return say(
            next(kinds, "Le modèle local n'a pas répondu. Ouvrez oMLX ou Ollama, puis recommencez.")
        )
    known = (say(french) for words, french in REFUSALS.items() if words in str(error))
    return next(known, say("Refusé : {reason}.", reason=error))


def answers(action: Callable) -> Callable:
    """One action at a time, although pywebview runs each call in its own thread; a refusal
    becomes a sentence for the page."""

    @wraps(action)
    def run(self: "Bridge", *args) -> dict:
        with TABLE_LOCK:
            try:
                return action(self, *args)
            except (
                ReviewError,
                FolderError,
                LabelConflict,
                IncompleteMasking,
                SystemRefusal,
            ) as error:
                return {"refused": sentence(error)}
            finally:
                if self._window:  # closing the window would lose the corrections: it asks first
                    self._window.confirm_close = bool(self._review and self._review.corrected)

    return run


class Bridge:
    """What the page can call. pywebview exposes every public name: the rest starts with "_"."""

    def __init__(self, folder: str | None = None) -> None:
        self._window = None
        self._review: Review | None = None
        self._left_out: dict[str, int] = {}
        # One thread: the model reads one document at a time, its answers change otherwise.
        self._model = ThreadPoolExecutor(max_workers=1)
        self._agent = None  # the name of the model, and its agent
        self._question: tuple[str, LLMDetection] | None = None  # the last one the model read
        self._wanted = ""  # the question as it stands now
        self._folder: Folder | None = None
        self._folder = Folder(folder) if folder else self._first_folder()

    # --- Documents ---------------------------------------------------------------------------

    @answers
    def documents(self, folder: str = "") -> dict:
        """Every original facing its copy, compared again with what is on the disk."""
        if folder and folder != self._folder.path.name:
            chosen = Folder(folder)
            self._leave()
            self._folder = chosen
        view = self._view() | {"source": None, "copies": None, "pairs": [], "problem": None}
        try:
            table = self._folder.read_table()
            view["copies"] = {"shown": shown(self._folder.approved), "usual": not table.copies}
            if source := listed(self._folder):
                view["source"] = {"shown": shown(source), "exists": source.is_dir()}
            view["pairs"] = [self._pair(p, source) for p in compare(self._folder)]
        except FolderError as error:
            view["problem"] = sentence(error)
        return view

    def mask_file(self, folder: str, path: str, again: bool = False) -> dict:
        """Long: without the lock, so that the person can go on reviewing in the meantime."""
        with TABLE_LOCK:
            review = self._review
            name = Folder(folder).read_table().name_of(path)
            if review and (review.folder.path.name, review.document) == (folder, name):
                if review.corrected:
                    return {"refused": say("Approuvez ou annulez d'abord vos corrections.")}
                self._review = None
        return self._run_model(self._mask, folder, Path(path), again)

    def _mask(self, folder: str, path: Path, again: bool) -> None:
        mask_with_model(Folder(folder), path, self._get_agent(), again)

    def _run_model(self, action: Callable, *args) -> dict:
        """In the thread of the model, without the lock."""
        try:
            self._model.submit(action, *args).result()
        except (
            FolderError,
            LabelConflict,
            IncompleteMasking,
            AgentRunError,
            SystemExit,
        ) as error:
            return {"refused": sentence(error)}
        return {}

    def _get_agent(self):
        name = current_model()
        if self._agent is None or self._agent[0] != name:  # another one was chosen
            self._agent = (name, create_masking_agent(build_model(name)))
        return self._agent[1]

    # --- The local model ---------------------------------------------------------------------

    def models(self) -> dict:
        """Those of the server, with what was measured here. Without the lock: it may not answer."""
        current = current_model()
        try:
            names, problem = by_merit(list_models()), ""
        except (ServerError, SystemExit) as error:
            names, problem = [], sentence(error)
        if names and current not in names:
            problem = say(
                MODEL_TROUBLES[ModelNotFoundError] if current else "Choisissez un modèle."
            )
        return {
            "current": title(current) if current else say("Aucun"),
            "problem": problem,
            "models": [
                {
                    "id": name,
                    "title": title(name),
                    "chosen": name == current,
                    "measure": measured(name),
                }
                for name in names
            ],
        }

    def choose_model(self, name: str) -> dict:
        """For the next documents: the one being read keeps the model it started with."""
        view = self.models()
        if name not in {model["id"] for model in view["models"]}:
            return {"refused": view["problem"] or say(MODEL_TROUBLES[ModelNotFoundError])}
        with TABLE_LOCK:
            write_settings(read_settings().model_copy(update={"model": name}))
            self._question = None  # to be read again, by the new one
        return self.models()

    def choose_language(self, name: str) -> dict:
        """The menu of macOS follows at the next opening: it is made only once."""
        with TABLE_LOCK:
            chosen = Settings.model_validate(read_settings().model_dump() | {"language": name})
            write_settings(chosen)
        if self._window:
            self._window.localization.update(leaving())
        return {}

    @answers
    def show(self, document: str = "") -> dict:
        """The approved copy, or their folder, in the file manager."""
        directory = self._folder.approved
        copy = directory / f"{document}.txt"
        if document and copy.exists():
            show_file(copy)
        elif directory.is_dir():
            open_path(directory)
        else:
            return {"refused": say("Aucune copie approuvée pour l'instant.")}
        return {}

    @answers
    def show_originals(self) -> dict:
        """Their folder, in the file manager."""
        directory = self._folder.read_table().place()
        if not directory or not directory.is_dir():
            return {"refused": say("Ce dossier est introuvable.")}
        open_path(directory)
        return {}

    @staticmethod
    def _pair(pair, source: Path | None) -> dict:
        original, inside = pair.original, source and source in pair.original.parents
        parent = original.parent.relative_to(source) if inside else shown(original.parent)
        return {
            "state": pair.state,
            "path": str(original),
            "name": original.name,
            "place": "" if str(parent) == "." else str(parent),
            "changed_at": time_of(original),
            "document": pair.document,
            "copied_at": time_of(pair.copy) if pair.copy else None,
            "approved": bool(pair.copy) and pair.copy.parent.name != "to_review",
        }

    # --- Choosing a folder -------------------------------------------------------------------

    @answers
    def browse(self, purpose: str, path: str = "") -> dict:
        """A folder of this computer: what it holds, and if it can be chosen."""
        table = self._folder.read_table()
        current = table.place() if purpose == "source" else table.copies or self._folder.approved
        directory = Path(path or current or Path.home()).expanduser()
        while not directory.is_dir():
            directory = directory.parent
        watched = locations.watcher(directory)
        home = Path.home()
        parents = [p for p in (directory, *directory.parents) if p == home or home in p.parents]
        recent = {t.source if purpose == "source" else t.copies for t in self._tables()}
        return {
            "path": str(directory),
            "crumbs": [
                {"name": say(PLACES["home"]) if p == home else p.name or str(p), "path": str(p)}
                for p in reversed(parents or [directory, *directory.parents])
            ],
            "folders": [
                self._line(p, watched or locations.own_watcher(p))
                for p in locations.subfolders(directory)
            ],
            "usual": [
                {"name": say(PLACES[name]), "path": str(p)}
                for name, p in locations.usual_places().items()
            ],
            "recent": [
                {"name": Path(p).name, "path": p}
                for p in sorted(filter(None, recent))
                if Path(p).is_dir()
            ],
            "verdict": self._verdict(purpose, directory, watched),
        }

    @answers
    def search(self, words: str) -> dict:
        """Folders found by name, or the one whose path was typed."""
        typed = Path(words.strip().strip('"')).expanduser()  # Windows copies a path in quotes
        if typed.is_absolute():
            return {"folders": [], "path": str(typed) if typed.is_dir() else None}
        found = [self._line(p, locations.watcher(p)) for p in locations.search(words)]
        return {"folders": found, "path": None}

    @answers
    def new_directory(self, purpose: str, parent: str, name: str) -> dict:
        name = name.strip()
        if not name or Path(name).name != name or name.startswith("."):
            return {"refused": say("Ce nom ne convient pas : ni « / », ni point au début.")}
        directory = Path(parent) / name
        try:
            directory.mkdir(mode=0o700, exist_ok=True)
        except OSError:
            return {"refused": say("Impossible de créer un dossier à cet endroit.")}
        return self.browse(purpose, str(directory))

    def ask_the_system(self, purpose: str, path: str) -> dict:
        """The usual dialog of the system. Without the lock: it can stay open for long."""
        import webview

        chosen = self._window.create_file_dialog(webview.FileDialog.FOLDER, directory=path)
        return self.browse(purpose, chosen[0]) if chosen else {}

    @answers
    def choose(self, purpose: str, path: str, add: bool = False) -> dict:
        """The place of the copies, or a directory of originals: it is opened if the list has it
        already, or else it joins the list under its own name. Without `add`, it takes the place
        of the one on view, if nothing was masked there or if that one is gone."""
        current = self._folder
        if purpose == "copies":
            current.set_copies(Path(path))
            return self.documents()
        directory, table = current.check_source(Path(path)), current.read_table()
        gone = bool(table.documents and (place := table.place()) and not place.is_dir())
        wanted = same_name(str(directory))
        listed_now = {same_name(str(place)): f for f, place in self._entries() if place}
        if not (chosen := listed_now.get(wanted)):
            stays = not add and (gone or not current.table_file.exists())
            chosen = current if stays else Folder(free_name(directory))
            chosen.set_source(directory)
        if chosen.path != current.path:
            self._leave()
            if not add:
                current.discard()
        self._folder = chosen
        return self.documents()

    def _verdict(self, purpose: str, directory: Path, watched: str | None) -> dict:
        folder = self._folder
        try:
            if purpose == "copies":
                chosen = folder.check_copies(directory)
                place = chosen / folder.path.name if chosen else folder.path / "approved"
                text = "Les copies approuvées iront dans {place}. Elles restent sur cet ordinateur."
                return {"ok": True, "text": say(text, place=shown(place))}
            folder.check_source(directory)
            files = files_in(directory)
        except FolderError as error:
            return {"ok": False, "text": sentence(error)}
        if not files:
            return {"ok": True, "text": say("Aucun fichier à cet endroit pour l'instant.")}
        kinds = Counter(KINDS.get(f.suffix.lower(), "non lu") for f in files)
        text = say(
            "{files}, sous-dossiers compris. Les originaux ne sont jamais modifiés.",
            files=", ".join(f"{n} {say(kind)}" for kind, n in kinds.most_common()),
        )
        if watched:
            note = "À savoir : ces originaux sont déjà suivis par {name}."
            text += " " + say(note, name=say(WATCHERS[watched]))
        return {"ok": True, "text": text}

    @staticmethod
    def _line(directory: Path, watched: str | None) -> dict:
        try:
            count = sum(p.suffix.lower() in KINDS for p in directory.iterdir() if p.is_file())
        except OSError:
            count = 0
        return {
            "name": directory.name,
            "path": str(directory),
            "shown": shown(directory),
            "count": count,
            "watched": say(WATCHERS[watched]) if watched else None,
        }

    # --- To the AI, and back -----------------------------------------------------------------

    @answers
    def question(self, text: str, documents: list, by_hand: list, readable: list) -> dict:
        """What the AI would receive. Rules and names of the folder only, until the model has
        read this very text: `checked` tells."""
        masked, checked = self._prepare(text, documents, by_hand, readable)
        entries = masked.labels.entries
        return {
            "lines": [pieces(line, entries) for line in masked.text.split("\n")],
            "text": masked.text,
            "checked": checked,
            "lost": [v for _, v in self._question[1].lost()] if checked and text.strip() else [],
        }

    def read_question(self, text: str) -> dict:
        """Long: the local model looks for the names that the rules cannot know."""
        text = self._wanted = plain_characters(text)

        def read() -> None:
            if text == self._wanted:  # otherwise the person typed further: a newer one waits
                self._question = (text, detect_with_llm(text, self._get_agent()))

        return self._run_model(read)

    @answers
    def give(
        self, text: str, documents: list, by_hand: list, readable: list, confirmed: bool = False
    ) -> dict:
        """Puts the whole message in the clipboard; the person pastes it where they want."""
        self._folder.check_own_place()
        with table_lock():
            masked, checked = self._prepare(text, documents, by_hand, readable)
            if not (checked or confirmed):
                return {"refused": say("Le modèle local n'a pas encore relu cette question.")}
            message = compose(self._folder, masked.text, documents)
            # Without its labels in the table, the answer could not be restored.
            table = self._folder.read_table()
            table.labels = masked.labels.entries
            table.given = sorted({*table.given, *LABEL.findall(masked.text)})
            self._folder.write_table(table)
        to_clipboard(message)
        return {"words": len(message.split())}

    def _prepare(self, text: str, documents: list, by_hand: list, readable: list):
        text = plain_characters(text)
        read = self._question and self._question[0] == text
        found = self._question[1].entities if read else detect(text)
        by_hand, readable = ([tuple(pair) for pair in pairs] for pairs in (by_hand, readable))
        masked = prepare_question(self._folder, text, found, documents, by_hand, readable)
        return masked, bool(read or not text.strip())

    @answers
    def answer(self, text: str) -> dict:
        """An answer of the AI with the real values, and what looks like a label but is not."""
        labels = Labels(self._folder.read_table().labels)
        count, left = restorable(text, labels)
        lines = [pieces(line, labels.entries) for line in text.split("\n")]
        return {"lines": lines, "count": count, "left": left}

    @answers
    def copy_answer(self, text: str) -> dict:
        to_clipboard(restore(text, Labels(self._folder.read_table().labels)))
        return {}

    @answers
    def save_answer(self, text: str) -> dict:
        path = self._folder.restore_text(text).path
        return {"name": path.name}

    @answers
    def show_answers(self) -> dict:
        open_path(self._folder.restored)
        return {}

    # --- Review ------------------------------------------------------------------------------

    @answers
    def open(self, document: str) -> dict:
        """Another copy. The corrections that were not approved are lost."""
        self._leave()
        self._review = Review(self._folder, document)
        self._left_out = self._read_left_out()
        return self._view()

    @answers
    def look(self, passage: str, text: str = "") -> dict:
        """How often these words are still readable, in the copy or in a masked question, and the
        type they seem to have."""
        count = count_passage(text, passage) if text else self._open().count(passage)
        return {"count": count, "category": suggest(passage)}

    @answers
    def mask(self, category: Category, passage: str) -> dict:
        labels = self._open().mask(category, passage)
        return self._view() | {"changed": [name.strip("[]") for name in labels]}

    @answers
    def reveal(self, label: str, mistake: bool = False) -> dict:
        self._open().reveal(label, mistake)
        return self._view()

    @answers
    def about(self, label: str) -> dict:
        """What unmasking a name would show, and the other ways to write it, still masked."""
        labels, name = self._folder.read_table().labels, f"[{label}]"
        counts = Counter(LABEL.findall(self._open().text))
        if name not in counts:
            raise ReviewError("this label is not in the copy")
        related = [n for n in counts if group(n) == group(name)]
        same = [n for n in related if labels[n].value == labels[name].value]
        return {
            "count": sum(counts[n] for n in same),
            "forms": [labels[n].surface for n in same],
            "others": [labels[n].surface for n in related if n not in same],
        }

    @answers
    def hide(self, label: str) -> dict:
        labels = self._open().hide(label)
        return self._view() | {"changed": [name.strip("[]") for name in labels]}

    @answers
    def undo(self) -> dict:
        self._open().undo()
        return self._view()

    @answers
    def approve(self, folder: str, document: str) -> dict:
        """The page names the copy that was read: another one may have been opened since."""
        if (folder, document) != (self._folder.path.name, self._open().document):
            return {"refused": say("Une autre copie s'est ouverte. Lisez-la avant de l'approuver.")}
        self._open().approve()
        self._review = None
        return self._view() | {"approved_now": document}

    @answers
    def open_original(self) -> dict:
        original = self._original()
        if not original or not original.exists():
            gone = "L'original n'est plus à sa place. Il a été déplacé ou supprimé."
            return {"refused": say(gone)}
        open_path(original)
        return {}

    def _leave(self) -> None:
        """Closes the copy: what was not approved is taken back, in the table too."""
        while self._review and self._review.corrected:
            self._review.undo()
        self._review = None

    def _open(self) -> Review:
        if self._review is None:
            raise ReviewError("no copy is open")
        return self._review

    @staticmethod
    def _names() -> list[str]:
        """The folders of the tool. The Finder can leave others beside: "dossier_01 copie"."""
        names = (p.parent.name for p in disk.ROOT.glob("*/table.json"))
        return sorted(name for name in names if disk.FOLDER_NAME.fullmatch(name))

    def _tables(self) -> list[Table]:
        """Without the damaged ones: told when their folder is opened."""
        tables = []
        for name in self._names():
            with suppress(FolderError):
                tables.append(Folder(name).read_table())
        return tables

    def _entries(self) -> list[tuple[Folder, Path | None]]:
        """What the list shows: one line for one directory of originals. The commands can make two
        folders for the same one: then the one on view, or the one with the most documents."""
        found = {}
        for name in self._names():
            folder = Folder(name)
            try:
                table = folder.read_table()
            except FolderError:  # told when that folder is opened
                table = Table()
            place = table.place()
            key = same_name(str(place)) if place else name
            on_view = bool(self._folder) and folder.path == self._folder.path
            rank = (on_view, len(table.documents))
            if key not in found or rank > found[key][0]:
                found[key] = (rank, folder, place)
        return [(folder, place) for _, folder, place in found.values()]

    def _first_folder(self) -> Folder:
        """The first folder with a copy to review, or the first one, or an empty new one."""
        folders = [folder for folder, _ in self._entries()]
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
            return {what: n for what, n in read_document(original)[1].items() if n}
        except FolderError:
            return {}

    def _view(self) -> dict:
        """All that the page shows."""
        try:
            current, whole = self._folder.read_table(), listed(self._folder)
            approved = documents_in(self._folder.approved)
        except FolderError:  # told by the screen Documents
            current, whole, approved = Table(), None, []
        origin, entries = current.place(), self._entries()
        called = short_names([place for _, place in entries if place])
        folders = [(called.get(place, f.path.name), f.path.name) for f, place in entries]
        names = [Path(original).name for original in current.documents.values()]
        view = {
            "folders": [
                {"id": name, "name": called_so}
                for called_so, name in sorted(folders, key=lambda f: f[0].casefold())
            ],
            "folder": self._folder.path.name,
            "origin": shown(origin) if origin else None,
            "beside": str(origin.parent) if origin else "",  # where to look for another one
            "holds": "" if whole else some(names),  # the only ones shown
            "waiting": self._waiting(),
            "approved": approved,
            "document": None,
        }
        if not self._review:
            return view
        original, table = self._original(), self._folder.read_table()
        labels = table.labels
        return view | {
            "document": self._review.document,
            "original": original.name if original and original.exists() else None,
            "left_out": {say(LEFT_OUT.get(k, k)): n for k, n in self._left_out.items()},
            "lost": [value for _, value in table.lost.get(self._review.document, [])],
            "corrected": self._review.corrected,
            "lines": [pieces(line, labels) for line in self._review.text.split("\n")],
            "values": values(LABEL.findall(self._review.text), labels),
            "readable": values(self._review.revealed, labels),
        }


def shown(path: Path) -> str:
    """A path as people read it: "~/Documents"."""
    home = Path.home()
    return str("~" / path.relative_to(home)) if home in path.parents else str(path)


def short_names(places: list[Path]) -> dict[Path, str]:
    """ "Vente", or "Tremblay/Vente" as soon as another one is called "Vente"."""

    def short(place: Path) -> str:
        for n in range(1, len(place.parts)):
            if sum(other.parts[-n:] == place.parts[-n:] for other in places) == 1:
                return "/".join(place.parts[-n:])
        return str(place)

    return {place: short(place) for place in places}


def free_name(directory: Path) -> str:
    """What the tool calls its own folder for these originals: the same name, if it is free."""
    name = re.sub(r"[^\w-]+", "-", unicodedata.normalize("NFC", directory.name)).strip("-")
    name = name or "dossier"
    names = chain([name], (f"{name}-{n}" for n in count(2)))
    return next(n for n in names if not (disk.ROOT / n).exists())


def time_of(path: Path) -> float | None:
    """In milliseconds, as JavaScript counts."""
    return path.stat().st_mtime * 1000 if path.exists() else None


def suggest(passage: str) -> Category:
    """The type to offer first for words that the tool missed."""
    passage = passage.strip()
    for found in detect(passage):
        if (found.start, found.end) == (0, len(passage)):
            return found.category
    if LOOKS_LIKE_AN_ADDRESS.match(passage):
        return "ADRESSE"
    return "PERSONNE" if passage[:1].isupper() else "NUMERO"


def some(names: list[str]) -> str:
    """The first two names, and how many others."""
    first = ", ".join(names[:2])
    return say("{names} et {n} de plus", names=first, n=len(names) - 2) if names[2:] else first


def documents_in(directory: Path) -> list[str]:
    names = (p.stem for p in directory.glob("document_*.txt"))
    return sorted(names, key=lambda name: (len(name), name))  # document_2 before document_10


def pieces(line: str, labels: dict[str, LabelEntry]) -> list[str | dict]:
    """A line cut around its labels, each one with the real value it stands for."""
    result, position = [], 0
    for m in LABEL_TO_RESTORE.finditer(line):
        name = label_in(m)
        if entry := labels.get(name):
            piece = {
                "label": name[1:-1],
                "group": group(name),
                "category": entry.category,
                "value": entry.surface,
                "can_be_shown": entry.category in REVEALABLE,
                "is_name": entry.category in MISTAKABLE,
            }
            result += [line[position : m.start()], piece]
            position = m.end()
    return [piece for piece in [*result, line[position:]] if piece]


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
                    "is_name": entry.category in MISTAKABLE,
                },
            )
            line["count"] += 1
            if entry.surface not in line["forms"]:
                line["forms"].append(entry.surface)
    return list(found.values())


def measured(name: str) -> dict | None:
    if name not in MEASURES:
        return None
    return asdict(MEASURES[name]) | {"note": say(MEASURES[name].note)}


def current_model() -> str:
    """The one chosen in the window, or the one of `.env`."""
    return read_settings().model or os.environ.get("LLM_MODEL", "")


def read_page() -> str:
    """One document: a page given as text cannot ask for its style nor its script."""
    page, style, script = (
        (PAGE / name).read_text(encoding="utf-8")
        for name in ("index.html", "style.css", "script.js")
    )
    page = page.replace("(instruction)", INSTRUCTION).replace("(version)", __version__)
    page = page.replace('<html lang="fr">', f'<html lang="{read_settings().language}">')
    script = script.replace('"english.json"', json.dumps(ENGLISH, ensure_ascii=False))
    return page.replace("/* style.css */", style).replace("/* script.js */", script)


def leaving() -> dict[str, str]:
    """The question asked when the window closes with corrections in it."""
    return {
        "global.quitConfirmation": say(
            "Fermer sans garder vos corrections ? La copie n'est pas encore approuvée."
        ),
        "global.quit": say("Fermer et les perdre"),
        "global.cancel": say("Garder mes corrections"),
    }


def show_window(folder: str | None = None) -> None:
    import webview  # here, so that the other commands do not load the system's interface

    check_web_view()
    if sys.platform == "darwin":  # for the menu: otherwise "python"
        from Foundation import NSBundle

        information = NSBundle.mainBundle().infoDictionary()
        information["CFBundleName"], information["CFBundleShortVersionString"] = TITLE, __version__
    bridge = Bridge(folder)
    bridge._window = webview.create_window(
        TITLE,
        html=read_page(),
        js_api=bridge,
        width=1360,
        height=860,
        min_size=(1120, 640),
        text_select=True,
        background_color="#f4f5f6",
        localization=leaving() | (FRENCH_MENU if read_settings().language == "fr" else {}),
    )
    # Private mode, no HTTP server: both are pywebview's defaults. On Linux, the clipboard needs Qt.
    options = {
        "linux": {"gui": "qt", "icon": str(PAGE.with_name("icon.png"))},
        "win32": {"icon": str(PAGE.with_name("icon.ico"))},
    }
    webview.start(**options.get(sys.platform, {}))
    bridge._leave()
