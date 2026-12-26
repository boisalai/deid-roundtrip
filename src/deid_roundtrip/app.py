"""An icon that opens the window without the Terminal: an app on macOS, a shortcut in the Start
menu on Windows, an entry of the applications menu on Linux.

`deid app` makes it. It holds no code and no key: it starts the project where it stands, with its
`.env`. Each computer makes its own.
"""

import os
import plistlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from deid_roundtrip import __version__
from deid_roundtrip.system import SystemRefusal, alert

NAME = "Dépersonnaliser"
IDENTIFIER = "local.deid-roundtrip"
PROJECT = Path(__file__).resolve().parents[2]
SIZES = (16, 32, 128, 256, 512)  # those that macOS asks for, each one also twice as large

# What the person sees on a Mac if nothing opens: there is no Terminal to read.
ALERT = (
    "/usr/bin/osascript -e 'on run argv' -e 'display alert (item 1 of argv) "
    "message (item 2 of argv) as critical' -e 'end run'"
)
LAUNCHER = """\
#!/bin/sh
# Made by "uv run deid app". No key here: it is read in the .env of the project.
project={project}
# The same sentence in French, then in English: the choice made in the window counts.
stop() {{
  if grep -q '"language": "en"' "$HOME/Depersonnalisation/settings.json" 2>/dev/null
  then {alert} "Dépersonnaliser cannot open" "$2"
  else {alert} "Dépersonnaliser ne peut pas s'ouvrir" "$1"
  fi
  exit 1
}}
cd "$project" 2>/dev/null || stop "Le projet n'est plus dans $project. \
Dans son nouveau dossier, lancez : uv run deid app" "The project is no longer in $project. \
In its new folder, run: uv run deid app"
[ -f .env ] || stop "Il manque le fichier .env dans $project." \
  "The file .env is missing in $project."
[ -x .venv/bin/python ] || stop "L'installation manque. Dans $project, lancez : uv sync" \
  "The installation is missing. In $project, run: uv sync"
set -a
. ./.env
set +a
export PYTHONUTF8=1
exec .venv/bin/python -m deid_roundtrip.app
"""


# The values come through the environment: nothing in a path can change these lines.
SHORTCUT = """\
$ErrorActionPreference = 'Stop'
$link = (New-Object -ComObject WScript.Shell).CreateShortcut($env:DEID_LINK)
$link.TargetPath = $env:DEID_PYTHON
$link.Arguments = '-X utf8 -m deid_roundtrip.app'
$link.WorkingDirectory = $env:DEID_PROJECT
$link.IconLocation = $env:DEID_ICON
$link.Save()
"""
ENTRY = """\
[Desktop Entry]
Type=Application
Name={name}
Comment=De-identify a document before giving it to an AI
Comment[fr]=Dépersonnaliser un document avant de le donner à une IA
Exec={python} -X utf8 -m deid_roundtrip.app
Path={project}
Icon={icon}
Terminal=false
Categories=Office;
"""


class AppError(Exception):
    pass


def build_app(directory: Path | None = None, project: Path = PROJECT) -> Path:
    """Makes the icon, or makes it again; returns where it is."""
    if not (project / "pyproject.toml").exists():
        raise AppError("run this command from the folder of the project")
    if sys.platform == "win32":
        return build_shortcut(directory, project)
    if sys.platform != "darwin":
        return build_entry(directory, project)
    app = (directory or Path.home() / "Applications") / f"{NAME}.app"
    if app.exists() and identifier(app) != IDENTIFIER:
        raise AppError(f"{app} is another app: nothing was changed")
    with tempfile.TemporaryDirectory() as temporary:
        new = Path(temporary) / app.name
        (new / "Contents/MacOS").mkdir(parents=True)
        (new / "Contents/Resources").mkdir()
        launcher = new / "Contents/MacOS/launch"
        text = LAUNCHER.format(project=shlex.quote(str(project)), alert=ALERT)
        launcher.write_text(text, encoding="utf-8")
        launcher.chmod(0o755)
        draw_icon(new / "Contents/Resources/icon.icns")
        information = {
            "CFBundleName": NAME,
            "CFBundleIdentifier": IDENTIFIER,
            "CFBundleExecutable": launcher.name,
            "CFBundleIconFile": "icon",
            "CFBundlePackageType": "APPL",
            "CFBundleShortVersionString": __version__,
            "CFBundleDevelopmentRegion": "fr",
            "NSHighResolutionCapable": True,
        }
        (new / "Contents/Info.plist").write_bytes(plistlib.dumps(information))
        # Signed for this Mac only: macOS then recognizes the app from one day to the next.
        run("/usr/bin/codesign", "--force", "--sign", "-", new)
        app.parent.mkdir(exist_ok=True)
        if app.exists():
            shutil.rmtree(app)
        shutil.move(new, app)
    return app


def build_shortcut(directory: Path | None, project: Path) -> Path:
    """In the Start menu of Windows. `pythonw` opens no console."""
    menu = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs"
    link = (directory or menu) / f"{NAME}.lnk"
    values = {
        "DEID_LINK": str(link),
        "DEID_PYTHON": str(project / ".venv/Scripts/pythonw.exe"),
        "DEID_PROJECT": str(project),
        "DEID_ICON": str(project / "src/deid_roundtrip/icon.ico"),
    }
    command = ("powershell", "-NoProfile", "-NonInteractive", "-Command", SHORTCUT)
    run(*command, env=os.environ | values)
    return link


def build_entry(directory: Path | None, project: Path) -> Path:
    """In the applications menu of Linux."""
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    entry = (directory or data / "applications") / f"{IDENTIFIER}.desktop"
    if "\n" in str(project):
        raise AppError("the path of the project holds a line break")
    # Escaped twice, as the standard asks: for the quotes of the command, then for the file.
    python = re.sub(r'(["`$\\])', r"\\\1", str(project / ".venv/bin/python")).replace("%", "%%")
    plain = {"project": project, "icon": project / "src/deid_roundtrip/icon.png"}
    written = {name: str(value).replace("\\", r"\\") for name, value in plain.items()}
    text = ENTRY.format(name=NAME, python='"' + python.replace("\\", r"\\") + '"', **written)
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text(text, encoding="utf-8")
    return entry


def identifier(app: Path) -> str | None:
    try:
        return plistlib.loads((app / "Contents/Info.plist").read_bytes()).get("CFBundleIdentifier")
    except (OSError, plistlib.InvalidFileException):
        return None


def draw_icon(file: Path) -> None:
    """From icon.svg to the format of macOS, in every size."""
    from AppKit import (
        NSBitmapImageFileTypePNG,
        NSBitmapImageRep,
        NSCalibratedRGBColorSpace,
        NSGraphicsContext,
        NSImage,
        NSMakeRect,
    )

    drawing = NSImage.alloc().initWithContentsOfFile_(str(Path(__file__).with_name("icon.svg")))
    with tempfile.TemporaryDirectory(suffix=".iconset") as images:
        for size in SIZES:
            for scale in (1, 2):
                side = size * scale
                image = NSBitmapImageRep.alloc().initWithBitmapDataPlanes_pixelsWide_pixelsHigh_bitsPerSample_samplesPerPixel_hasAlpha_isPlanar_colorSpaceName_bytesPerRow_bitsPerPixel_(  # noqa: E501
                    None, side, side, 8, 4, True, False, NSCalibratedRGBColorSpace, 0, 0
                )
                NSGraphicsContext.saveGraphicsState()
                context = NSGraphicsContext.graphicsContextWithBitmapImageRep_(image)
                NSGraphicsContext.setCurrentContext_(context)
                drawing.drawInRect_(NSMakeRect(0, 0, side, side))
                NSGraphicsContext.restoreGraphicsState()
                name = f"icon_{size}x{size}{'@2x' if scale == 2 else ''}.png"
                data = image.representationUsingType_properties_(NSBitmapImageFileTypePNG, {})
                data.writeToFile_atomically_(str(Path(images) / name), True)
        run("/usr/bin/iconutil", "--convert", "icns", "--output", file, images)


def run(*command: str | Path, env: dict[str, str] | None = None) -> None:
    try:
        subprocess.run(command, check=True, capture_output=True, env=env)
    except (OSError, subprocess.CalledProcessError) as error:
        raise AppError(f"{command[0]} failed: nothing was changed") from error


def read_settings_file(file: Path) -> None:
    """The `.env` of the project. The app of the Mac has read it already: nothing is replaced."""
    if not file.exists():
        return  # the window tells it
    for line in file.read_text(encoding="utf-8").splitlines():
        name, equals, value = line.strip().removeprefix("export ").partition("=")
        if equals and not name.startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("'\""))


def main() -> None:
    """What the icon starts. An error is told in a dialog, by its kind only: its message may quote
    a document."""
    try:
        read_settings_file(PROJECT / ".env")
        from deid_roundtrip.window import show_window

        show_window()
    except (Exception, SystemExit) as error:
        try:
            from deid_roundtrip.language import say
        except Exception:  # the installation itself may be broken
            say = str.format
        title = say("{name} s'est arrêté", name=NAME)
        advice = "Erreur : {error}. Dans {project}, lancez : uv sync, puis rouvrez l'app."
        advice = say(advice, error=type(error).__name__, project=PROJECT)
        if isinstance(error, SystemRefusal):
            advice = say("Il manque WebView2, de Microsoft. Installez-le, puis rouvrez l'app.")
        alert(title, advice)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
