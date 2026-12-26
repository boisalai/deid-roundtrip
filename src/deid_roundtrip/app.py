"""An icon that opens the window without the Terminal. macOS only.

`deid app` makes a small app in ~/Applications. It holds no code and no key: it starts the project
where it stands, with its `.env`. Each Mac makes its own.
"""

import plistlib
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from deid_roundtrip import __version__

NAME = "Dépersonnaliser"
IDENTIFIER = "local.deid-roundtrip"
PROJECT = Path(__file__).resolve().parents[2]
SIZES = (16, 32, 128, 256, 512)  # those that macOS asks for, each one also twice as large

# What the person sees if nothing opens: there is no Terminal to read.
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


class AppError(Exception):
    pass


def build_app(directory: Path | None = None, project: Path = PROJECT) -> Path:
    """Makes the app, or makes it again; returns where it is."""
    if not (project / "pyproject.toml").exists():
        raise AppError("run this command from the folder of the project")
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


def run(*command: str | Path) -> None:
    try:
        subprocess.run(command, check=True, capture_output=True)
    except (OSError, subprocess.CalledProcessError) as error:
        raise AppError(f"{command[0]} failed: nothing was changed") from error


def main() -> None:
    """What the app starts. An error is told in a dialog, by its kind only: its message may quote
    a document."""
    try:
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
        subprocess.run([*shlex.split(ALERT), title, advice], check=False, capture_output=True)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
