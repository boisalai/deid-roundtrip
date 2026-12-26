"""What changes from one system to the other. The real clipboard of Windows is only tried there."""

import configparser
import json
import os
import shutil
import subprocess
import sys

import pytest

from deid_roundtrip import app, cli, locations, system, window
from deid_roundtrip.window import Bridge


@pytest.fixture
def home(tmp_path, monkeypatch):
    """A home folder of its own, on any system."""
    result = tmp_path / "maison"
    result.mkdir()
    monkeypatch.setattr(locations.Path, "home", lambda: result)
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(result))
    for name in ("APPDATA", "LOCALAPPDATA", "XDG_CONFIG_HOME", "XDG_DATA_HOME", "OneDrive"):
        monkeypatch.delenv(name, raising=False)
    return result


# --- Opening a folder, filling the clipboard ----------------------------------------------


@pytest.mark.parametrize(("name", "command"), [("darwin", "open"), ("linux", "xdg-open")])
def test_a_folder_opens_with_the_command_of_the_system(monkeypatch, tmp_path, name, command):
    asked = []
    monkeypatch.setattr(sys, "platform", name)
    for start in ("run", "Popen"):
        monkeypatch.setattr(system.subprocess, start, lambda c, **_: asked.append(c))
    system.open_path(tmp_path)
    system.show_file(tmp_path / "document_1.txt")
    assert asked[0] == [command, str(tmp_path)]
    assert asked[1][0] == command and asked[1][-1].startswith(str(tmp_path))


def test_nothing_to_open_with_is_told(monkeypatch, tmp_path):
    def missing(*_, **__):
        raise FileNotFoundError

    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(system.subprocess, "Popen", missing)
    bridge = Bridge("dossier_01")
    (tmp_path / "Vente").mkdir()
    bridge.choose("source", str(tmp_path / "Vente"))
    assert "Aucune application" in bridge.show_originals()["refused"]


def test_a_clipboard_that_does_not_answer_is_told(monkeypatch):
    def busy(_):
        raise system.SystemRefusal("the clipboard is not available")

    monkeypatch.setattr(window, "to_clipboard", busy)
    assert "presse-papiers" in Bridge("dossier_01").copy_answer("Bonjour.")["refused"]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_the_clipboard_of_windows_keeps_the_text_here():
    import ctypes
    from ctypes import wintypes as w

    text = "Gilles Rousseau, 100 000 $ — « Lévis »\nfin"
    system.to_clipboard(text)
    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    user.GetClipboardData.restype, user.GetClipboardData.argtypes = w.HANDLE, [w.UINT]
    kernel.GlobalLock.restype, kernel.GlobalLock.argtypes = w.LPVOID, [w.HANDLE]
    kernel.GlobalUnlock.argtypes = [w.HANDLE]
    assert user.OpenClipboard(None)
    try:
        held = user.GetClipboardData(13)
        assert ctypes.wstring_at(kernel.GlobalLock(held)) == text.replace("\n", "\r\n")
        kernel.GlobalUnlock(held)
        for mark in system.KEEP_HERE:
            held = user.GetClipboardData(user.RegisterClipboardFormatW(mark))
            assert held and ctypes.string_at(kernel.GlobalLock(held), 4) == bytes(4)
            kernel.GlobalUnlock(held)
    finally:
        user.CloseClipboard()


# --- The clouds ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "name",
    ["Dropbox", "OneDrive", "OneDrive - Étude Roy", "Google Drive", "Mon Drive", "Nextcloud"],
)
def test_the_usual_name_of_a_cloud_is_enough(home, name):
    place = home / name / "Copies"
    place.mkdir(parents=True)
    assert locations.watcher(place) == locations.CLOUD
    deeper = home / "Clients" / name  # a folder of the person, not of the cloud
    deeper.mkdir(parents=True)
    assert locations.own_watcher(deeper) is None


def test_a_cloud_under_another_name(home, monkeypatch):
    for name in ("Bureau partagé", "Travail", "Boîte", "Équipe", "Dossier"):
        (home / name / "Copies").mkdir(parents=True)
        assert locations.watcher(home / name / "Copies") is None
    monkeypatch.setenv("OneDriveCommercial", str(home / "Bureau partagé"))
    (home / ".dropbox").mkdir()
    accounts = json.dumps({"personal": {"path": str(home / "Travail")}})
    (home / ".dropbox/info.json").write_text(accounts, "utf-8")
    (home / "Boîte/.sync_0a1b2c.db").touch()  # Nextcloud
    monkeypatch.setattr(locations, "sync_roots", lambda: iter([str(home / "Équipe")]))
    for name in ("Bureau partagé", "Travail", "Boîte", "Équipe"):
        assert locations.watcher(home / name / "Copies") == locations.CLOUD, name
    assert locations.watcher(home / "Dossier/Copies") is None


@pytest.mark.parametrize("content", ["", "[]", '{"personal": null}', '{"personal": {}}'])
def test_a_damaged_list_of_dropbox_stops_nothing(home, content):
    (home / ".dropbox").mkdir()
    (home / ".dropbox/info.json").write_text(content, "utf-8")
    assert locations.watcher(home / "Copies") is None


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_what_the_registry_of_windows_declares(home, monkeypatch):
    import winreg

    place = home / "Nuage"
    place.mkdir()
    # The part of the user: the other one asks for an administrator.
    monkeypatch.setattr(winreg, "HKEY_LOCAL_MACHINE", winreg.HKEY_CURRENT_USER)
    monkeypatch.setattr(locations, "SYNC_ROOTS", r"SOFTWARE\deid-roundtrip-test")
    assert locations.watcher(place) is None
    service = rf"{locations.SYNC_ROOTS}\Service!S-1-5!Compte"
    keys = [rf"{service}\UserSyncRoots", service, rf"{locations.SYNC_ROOTS}\Sans dossier"]
    try:
        for key in keys:
            winreg.CreateKey(winreg.HKEY_CURRENT_USER, key).Close()
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, keys[0]) as key:
            winreg.SetValueEx(key, "S-1-5", 0, winreg.REG_SZ, str(place))
        assert locations.watcher(place / "Copies") == locations.CLOUD
    finally:
        for key in [*keys, locations.SYNC_ROOTS]:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)


# --- Finding a folder ---------------------------------------------------------------------


def test_a_search_without_an_index(home, monkeypatch):
    for path in ("Clients/Étude Roy/Vente", "Clients/.cache/Vente", "VENTES 2026"):
        (home / path).mkdir(parents=True)
    monkeypatch.setattr(sys, "platform", "linux")
    assert locations.search(" vente ") == [home / "VENTES 2026", home / "Clients/Étude Roy/Vente"]
    assert locations.search("etude") == [home / "Clients/Étude Roy"]
    assert locations.search("  ") == []
    assert locations.walk("vente", seconds=0) == []


def test_the_usual_places_of_linux_have_their_own_names(home, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    for name in ("Bureau", "Documents", ".config"):
        (home / name).mkdir()
    lines = 'XDG_DESKTOP_DIR="$HOME/Bureau"\nXDG_DOWNLOAD_DIR="$HOME/Absent"\n'
    (home / ".config/user-dirs.dirs").write_text(lines, "utf-8")
    places = {"home": home, "documents": home / "Documents", "desktop": home / "Bureau"}
    assert locations.usual_places() == places
    names = [place["name"] for place in Bridge("dossier_01").browse("source")["usual"]]
    assert names == ["Départ", "Documents", "Bureau"]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_the_usual_places_of_windows():
    places = locations.usual_places()
    assert {"home", "documents", "desktop"} <= set(places)


def test_a_path_copied_from_windows_has_quotes(tmp_path):
    assert Bridge("dossier_01").search(f'"{tmp_path}"')["path"] == str(tmp_path)


# --- The icon -----------------------------------------------------------------------------


@pytest.fixture
def project(tmp_path):
    result = tmp_path / 'Projet "essai" $HOME 100%'
    result.mkdir()
    (result / "pyproject.toml").touch()
    return result


@pytest.mark.skipif(sys.platform == "win32", reason="no such name on Windows")
def test_the_entry_of_linux(project, home, monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    made = app.build_app(project=project)
    assert made == home / ".local/share/applications/local.deid-roundtrip.desktop"
    entry = configparser.RawConfigParser(strict=True)
    entry.optionxform = str
    entry.read_string(made.read_text("utf-8"))
    values = entry["Desktop Entry"]
    assert values["Name"] == "Dépersonnaliser" and values["Path"] == str(project)
    escaped = str(project).replace('"', r"\\" + '"').replace("$", r"\\$").replace("%", "%%")
    assert values["Exec"] == f'"{escaped}/.venv/bin/python" -X utf8 -m deid_roundtrip.app'
    if shutil.which("desktop-file-validate"):
        subprocess.run(["desktop-file-validate", made], check=True)


def test_the_shortcut_of_windows(tmp_path, monkeypatch):
    project, asked = tmp_path / "Projet d'essai", []
    project.mkdir()
    (project / "pyproject.toml").touch()
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(app.subprocess, "run", lambda c, **o: asked.append((c, o["env"])))
    made = app.build_app(project=project)
    assert made == tmp_path / "Microsoft/Windows/Start Menu/Programs/Dépersonnaliser.lnk"
    (command, values), *_ = asked
    assert command[0] == "powershell" and not any("Projet" in part for part in command)
    assert values["DEID_LINK"] == str(made) and values["DEID_PROJECT"] == str(project)
    assert values["DEID_PYTHON"].endswith("pythonw.exe") and "PATH" in {k.upper() for k in values}


def test_the_settings_are_read_when_no_shell_did(tmp_path, monkeypatch):
    for name in ("LLM_MODEL", "LLM_BASE_URL", "PYTHONUTF8"):
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    monkeypatch.setenv("LLM_API_KEY", "already there")
    file = tmp_path / ".env"
    app.read_settings_file(file)  # none yet: the window tells it
    lines = '# A comment = nothing\n\nexport LLM_MODEL="any model"\nLLM_API_KEY=other\n'
    file.write_text(lines + "LLM_BASE_URL = http://127.0.0.1:11434/v1\n", "utf-8")
    app.read_settings_file(file)
    assert os.environ["LLM_MODEL"] == "any model"
    assert os.environ["LLM_BASE_URL"] == "http://127.0.0.1:11434/v1"
    assert os.environ["LLM_API_KEY"] == "already there"


def test_an_error_never_quotes_the_document(monkeypatch):
    shown = []
    monkeypatch.setattr(app, "read_settings_file", lambda _: None)
    monkeypatch.setattr(app, "alert", lambda *texts: shown.append(" ".join(texts)))
    for error, said in (
        (ValueError("Gilles ROUSSEAU"), "ValueError"),
        (system.SystemRefusal("WebView2 is missing"), "WebView2"),
    ):

        def fails(error=error):
            raise error

        monkeypatch.setattr(window, "show_window", fails)
        with pytest.raises(SystemExit):
            app.main()
        assert said in shown[-1] and "ROUSSEAU" not in shown[-1]


@pytest.mark.parametrize(
    ("name", "said"), [("darwin", "Spotlight"), ("win32", "Start"), ("linux", "applications menu")]
)
def test_where_the_icon_is(monkeypatch, capsys, name, said):
    monkeypatch.setattr(cli, "build_app", lambda: "somewhere")
    monkeypatch.setattr(sys, "platform", name)
    cli.main(["app"])
    assert said in capsys.readouterr().out
