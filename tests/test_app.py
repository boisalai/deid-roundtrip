"""The app that opens the window without the Terminal. Built in a temporary folder, never opened."""

import plistlib
import shlex
import subprocess
import sys

import pytest

from deid_roundtrip import app, cli, folder
from deid_roundtrip.models import Settings, write_settings

pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason="macOS only")


@pytest.fixture
def project(tmp_path):
    """The name holds what a shell could misread."""
    result = tmp_path / "Projet d'essai $HOME"
    (result / ".venv/bin").mkdir(parents=True)
    (result / "pyproject.toml").touch()
    (result / ".env").write_text('LLM_API_KEY=not-a-real-key\nLLM_MODEL="any model"\n')
    python = result / ".venv/bin/python"
    python.write_text('#!/bin/sh\necho "$PWD | $* | $LLM_MODEL | $PYTHONUTF8"\n')
    python.chmod(0o755)
    return result


def start(made) -> str:
    """Runs the launcher; the alert is written instead of shown."""
    launcher = made / "Contents/MacOS/launch"
    text = launcher.read_text("utf-8").replace(app.ALERT, "echo")
    return subprocess.run(["/bin/sh", "-c", text], capture_output=True, text=True).stdout.strip()


def test_the_app_starts_the_project_with_its_settings(project, tmp_path):
    made = app.build_app(tmp_path / "Applications", project)
    assert start(made) == f"{project} | -m deid_roundtrip.app | any model | 1"
    information = plistlib.loads((made / "Contents/Info.plist").read_bytes())
    assert information["CFBundleName"] == "Dépersonnaliser"
    assert (made / "Contents/Resources/icon.icns").read_bytes().startswith(b"icns")
    subprocess.run(["/usr/bin/codesign", "--verify", "--strict", made], check=True)


def test_the_app_holds_no_key(project, tmp_path):
    made = app.build_app(tmp_path / "Applications", project)
    files = [f for f in made.rglob("*") if f.is_file()]
    assert files and not any(b"not-a-real-key" in f.read_bytes() for f in files)


@pytest.mark.parametrize(
    ("gone", "said"),
    [(".env", "le fichier .env"), (".venv/bin/python", "uv sync"), ("", "uv run deid app")],
)
def test_what_is_missing_is_told(project, tmp_path, gone, said):
    made = app.build_app(tmp_path / "Applications", project)
    if gone:
        (project / gone).unlink()
    else:
        project.rename(tmp_path / "ailleurs")
    assert said in start(made)


def test_what_is_missing_is_told_in_the_language_of_the_window(project, tmp_path, monkeypatch):
    made = app.build_app(tmp_path / "Applications", project)
    (project / ".env").unlink()
    monkeypatch.setattr(folder, "ROOT", tmp_path / "Depersonnalisation")
    monkeypatch.setenv("HOME", str(tmp_path))
    write_settings(Settings(language="en"))
    assert start(made) == f"Dépersonnaliser cannot open The file .env is missing in {project}."
    write_settings(Settings(language="fr"))
    assert "Il manque" in start(made)


def test_made_again_but_never_over_another_app(project, tmp_path):
    made = app.build_app(tmp_path, project)
    assert app.build_app(tmp_path, project) == made
    (made / "Contents/Info.plist").write_bytes(plistlib.dumps({"CFBundleIdentifier": "other"}))
    with pytest.raises(app.AppError, match="another app"):
        app.build_app(tmp_path, project)
    with pytest.raises(app.AppError, match="folder of the project"):
        app.build_app(tmp_path, tmp_path)


def test_an_error_never_quotes_the_document(monkeypatch):
    from deid_roundtrip import window

    def fails():
        raise ValueError("Gilles ROUSSEAU")

    shown = []
    monkeypatch.setattr(window, "show_window", fails)
    monkeypatch.setattr(app.subprocess, "run", lambda command, **_: shown.append(command))
    with pytest.raises(SystemExit):
        app.main()
    told = shlex.join(shown[0])
    assert "ValueError" in told and "ROUSSEAU" not in told


def test_the_command(monkeypatch, capsys):
    monkeypatch.setattr(cli, "build_app", lambda: "~/Applications/Essai.app")
    cli.main(["app"])
    assert "Made: ~/Applications/Essai.app" in capsys.readouterr().out
