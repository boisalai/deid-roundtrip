"""Folders of this computer: where the originals are, and where a copy may go.

A copy must stay on this machine until a person gives it: a place that a cloud, Syncthing or Git
watches would send it elsewhere at once.
"""

import json
import os
import re
import subprocess
import sys
import unicodedata
from collections import deque
from collections.abc import Iterator
from pathlib import Path
from time import monotonic

ICLOUD, CLOUD, SYNCTHING, GIT = "iCloud", "a cloud", "Syncthing", "Git"
# The usual names, in the home folder or at the top of a drive: some clouds say nowhere else where
# they are. "OneDrive - Company", "Dropbox (Personal)".
CLOUD_NAMES = re.compile(
    r"(Dropbox|OneDrive|Google ?Drive|My Drive|Mon Drive|iCloud ?Drive|Nextcloud|ownCloud"
    r"|pCloud ?Drive|MEGA|MEGAsync|Proton ?Drive|Box|Box Sync)( - .+| ?\(.+\))?",
    re.IGNORECASE,
)
# https://learn.microsoft.com/windows/win32/shell/integrate-cloud-storage
SYNC_ROOTS = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\SyncRootManager"
KNOWN_FOLDERS = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"


def own_watcher(directory: Path) -> str | None:
    """What watches this very folder, whatever its parents."""
    if (directory / ".git").exists():
        return GIT
    if (directory / ".stfolder").exists():
        return SYNCTHING
    library = Path.home() / "Library"
    if directory == library / "Mobile Documents" or in_icloud(directory):
        return ICLOUD
    if directory == library / "CloudStorage":  # Google Drive, Dropbox, OneDrive
        return CLOUD
    if directory.parent in (Path.home(), Path(directory.anchor)):
        if CLOUD_NAMES.fullmatch(directory.name):
            return CLOUD
    # In the home folder, ".dropbox" is a folder: the settings of Dropbox, not its files.
    if (directory / ".dropbox").is_file() or (directory / ".shortcut-targets-by-id").exists():
        return CLOUD  # Dropbox and Google Drive
    if directory in cloud_folders():
        return CLOUD
    if any(re.match(r"\._?sync_", file.name) for file in directory.glob("*sync_*.db")):
        return CLOUD  # Nextcloud and ownCloud
    return None


def in_icloud(path: Path) -> bool:
    """macOS says it itself: "Documents" and "Desktop" are in iCloud if the user chose so."""
    try:
        from Foundation import NSURL, NSFileManager
    except ImportError:  # not on macOS
        return False
    url = NSURL.fileURLWithPath_(str(path))
    return bool(NSFileManager.defaultManager().isUbiquitousItemAtURL_(url))


def cloud_folders() -> set[Path]:
    """Those that the clouds declare themselves: Dropbox in a file, the others to Windows."""
    names = ("OneDrive", "OneDriveConsumer", "OneDriveCommercial")
    found = [os.environ.get(name) for name in names] + list(sync_roots())
    for parent in (os.environ.get("APPDATA"), os.environ.get("LOCALAPPDATA"), "~"):
        file = Path(parent or "~").expanduser() / ("Dropbox" if parent != "~" else ".dropbox")
        try:
            accounts = json.loads((file / "info.json").read_text(encoding="utf-8")).values()
            found += [account["path"] for account in accounts]
        except (OSError, ValueError, AttributeError, KeyError, TypeError):
            continue
    return {Path(os.path.realpath(place)) for place in found if place}


def sync_roots() -> Iterator[str]:
    """What OneDrive, iCloud and others registered with Windows."""
    if sys.platform != "win32":
        return
    import winreg

    def entries(read, key) -> Iterator:
        for i in range(winreg.QueryInfoKey(key)[0 if read is winreg.EnumKey else 1]):
            yield read(key, i)

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SYNC_ROOTS) as services:
            for service in entries(winreg.EnumKey, services):
                try:
                    with winreg.OpenKey(services, rf"{service}\UserSyncRoots") as places:
                        yield from (str(v) for _, v, _ in entries(winreg.EnumValue, places))
                except OSError:  # this service declares no place
                    continue
    except OSError:  # no service at all
        return


def watcher(path: Path) -> str | None:
    """What would send elsewhere a file put here; the folder does not have to exist yet."""
    return next(filter(None, map(own_watcher, [path, *path.parents])), None)


def usual_places() -> dict[str, Path]:
    """The home folder and the three others that people know. Linux translates their names, and
    Windows can move them into OneDrive."""
    home = Path.home()
    places = {"documents": home / "Documents", "desktop": home / "Desktop"}
    places["downloads"] = home / "Downloads"
    if sys.platform == "win32":
        import winreg

        downloads = "{374DE290-123F-4565-9164-39C4925E467B}"
        for name, value in zip(places, ("Personal", "Desktop", downloads), strict=True):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, KNOWN_FOLDERS) as key:
                    path = os.path.expandvars(winreg.QueryValueEx(key, value)[0])
                places[name] = Path(path)
            except OSError:
                continue
    elif sys.platform != "darwin":
        settings = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config") / "user-dirs.dirs"
        try:
            text = settings.read_text(encoding="utf-8")
        except OSError:
            text = ""
        for name, value in zip(places, ("DOCUMENTS", "DESKTOP", "DOWNLOAD"), strict=True):
            if said := re.search(rf'^XDG_{value}_DIR="(.+)"$', text, re.MULTILINE):
                places[name] = Path(said[1].replace("$HOME", str(home)))
    return {"home": home} | {name: path for name, path in places.items() if path.is_dir()}


def subfolders(directory: Path) -> list[Path]:
    try:
        found = [
            Path(e.path)
            for e in os.scandir(directory)
            if e.is_dir(follow_symlinks=False) and not e.is_junction()
        ]
    except OSError:
        return []
    return sorted((p for p in found if not hidden(p)), key=lambda p: p.name.casefold())


def hidden(path: Path) -> bool:
    if path.name.startswith((".", "~$", "$")):
        return True
    return path in (Path.home() / "Library", Path.home() / "AppData")


def search(words: str, limit: int = 40) -> list[Path]:
    """Folders of the user whose name holds these words, on this computer."""
    if not words.strip():
        return []
    found = spotlight(words) if sys.platform == "darwin" else walk(words)
    return sorted(found, key=lambda p: (len(p.parts), p.name.casefold()))[:limit]


def spotlight(words: str) -> list[Path]:
    quoted = words.strip().replace("\\", "\\\\").replace("'", "\\'").replace("*", "\\*")
    query = f"kMDItemContentType == 'public.folder' && kMDItemDisplayName == '*{quoted}*'cd"
    command = ["mdfind", "-onlyin", str(Path.home()), query]
    try:
        output = subprocess.run(command, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    home = Path.home()
    paths = [Path(line) for line in output.splitlines()]
    return [p for p in paths if not any(hidden(q) for q in (p, *p.parents) if home in q.parents)]


def walk(words: str, seconds: float = 3) -> list[Path]:
    """Linux and Windows have no index that is always there: the folders are read, the nearest
    first, for a few seconds."""
    wanted, found, waiting = plain(words.strip()), [], deque([Path.home()])
    end = monotonic() + seconds
    while waiting and monotonic() < end:
        inside = subfolders(waiting.popleft())
        found += [p for p in inside if wanted in plain(p.name)]
        waiting.extend(inside)
    return found


def plain(name: str) -> str:
    """Without accents nor capitals, as Spotlight compares."""
    letters = unicodedata.normalize("NFD", name)
    return "".join(c for c in letters if not unicodedata.combining(c)).casefold()
