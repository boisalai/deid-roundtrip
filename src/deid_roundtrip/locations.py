"""Folders of this Mac: where the originals are, and where a copy may go.

A copy must stay on this machine until a person gives it: a place that a cloud, Syncthing or Git
watches would send it elsewhere at once.
"""

import os
import subprocess
from pathlib import Path

ICLOUD, CLOUD, SYNCTHING, GIT = "iCloud", "a cloud", "Syncthing", "Git"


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
    return None


def in_icloud(path: Path) -> bool:
    """macOS says it itself: "Documents" and "Desktop" are in iCloud if the user chose so."""
    try:
        from Foundation import NSURL, NSFileManager
    except ImportError:  # not on macOS
        return False
    url = NSURL.fileURLWithPath_(str(path))
    return bool(NSFileManager.defaultManager().isUbiquitousItemAtURL_(url))


def watcher(path: Path) -> str | None:
    """What would send elsewhere a file put here; the folder does not have to exist yet."""
    return next(filter(None, map(own_watcher, [path, *path.parents])), None)


def subfolders(directory: Path) -> list[Path]:
    try:
        found = [Path(e.path) for e in os.scandir(directory) if e.is_dir(follow_symlinks=False)]
    except OSError:
        return []
    return sorted((p for p in found if not hidden(p)), key=lambda p: p.name.casefold())


def hidden(path: Path) -> bool:
    return path.name.startswith((".", "~$")) or path == Path.home() / "Library"


def search(words: str, limit: int = 40) -> list[Path]:
    """Folders of the user whose name holds these words, found by Spotlight, on this Mac."""
    quoted = words.strip().replace("\\", "\\\\").replace("'", "\\'").replace("*", "\\*")
    if not quoted:
        return []
    query = f"kMDItemContentType == 'public.folder' && kMDItemDisplayName == '*{quoted}*'cd"
    command = ["mdfind", "-onlyin", str(Path.home()), query]
    try:
        output = subprocess.run(command, capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    home = Path.home()
    paths = [Path(line) for line in output.splitlines()]
    seen = [p for p in paths if not any(hidden(q) for q in (p, *p.parents) if home in q.parents)]
    return sorted(seen, key=lambda p: (len(p.parts), p.name.casefold()))[:limit]
