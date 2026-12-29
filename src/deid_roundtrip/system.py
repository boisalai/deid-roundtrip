"""What only the system can do: open a folder, fill the clipboard, show a message.

The code for Windows follows Microsoft's documentation. It ran under Wine, never on a real Windows.
"""

import os
import shutil
import subprocess
import sys
import time
from functools import cache
from pathlib import Path
from threading import Event

# On Windows, the clipboard has a history and can go to the other devices of the person.
# https://learn.microsoft.com/windows/win32/dataxchg/clipboard-formats
KEEP_HERE = (
    "ExcludeClipboardContentFromMonitorProcessing",
    "CanIncludeInClipboardHistory",
    "CanUploadToCloudClipboard",
)
# On Linux, what password managers say to Klipper and KDE Connect.
SECRET = ("x-kde-passwordManagerHint", b"secret")


class SystemRefusal(Exception):
    """The system did not do it; the message holds no text from the document."""


def lock_file(descriptor: int) -> bool:
    """Takes this open file for this program alone; False if another one has it. The system gives
    it back when the file is closed, or when the program stops, even by accident."""
    try:
        if sys.platform == "win32":
            import msvcrt

            msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (BlockingIOError, PermissionError):
        return False
    return True


def open_path(path: Path) -> None:
    """A folder in the file manager, or a file in its usual app."""
    try:
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.run(["open", str(path)], check=False)
        else:  # it can last as long as the app that it opens
            quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
            subprocess.Popen(["xdg-open", str(path)], start_new_session=True, **quiet)
    except OSError:
        raise SystemRefusal("nothing here can open this") from None


def show_file(file: Path) -> None:
    """The file, selected in its folder. Linux has no common way to select it: its folder opens."""
    if sys.platform == "darwin":
        subprocess.run(["open", "-R", str(file)], check=False)
    elif sys.platform == "win32":  # no path holds a quote on Windows
        subprocess.Popen(f'explorer /select,"{file}"')
    else:
        open_path(file.parent)


def to_clipboard(text: str) -> None:
    """For this computer only: the system could otherwise offer it to other devices."""
    if sys.platform == "darwin":
        mac_clipboard(text)
    elif sys.platform == "win32":
        windows_clipboard(text)
    else:
        linux_clipboard(text)


def mac_clipboard(text: str) -> None:
    from AppKit import (
        NSPasteboard,
        NSPasteboardContentsCurrentHostOnly,
        NSPasteboardTypeString,
    )

    board = NSPasteboard.generalPasteboard()
    board.prepareForNewContentsWithOptions_(NSPasteboardContentsCurrentHostOnly)
    board.setString_forType_(text, NSPasteboardTypeString)


def windows_clipboard(text: str) -> None:
    """The three marks come first: without them, the text is not placed."""
    import ctypes
    from ctypes import wintypes as w

    user, kernel = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    for function, result, *arguments in (
        (user.CreateWindowExW, w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, *[ctypes.c_int] * 4,
         w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID),
        (user.DestroyWindow, w.BOOL, w.HWND),
        (user.OpenClipboard, w.BOOL, w.HWND),
        (user.EmptyClipboard, w.BOOL),
        (user.CloseClipboard, w.BOOL),
        (user.RegisterClipboardFormatW, w.UINT, w.LPCWSTR),
        (user.SetClipboardData, w.HANDLE, w.UINT, w.HANDLE),
        (kernel.GlobalAlloc, w.HGLOBAL, w.UINT, ctypes.c_size_t),
        (kernel.GlobalLock, w.LPVOID, w.HGLOBAL),
        (kernel.GlobalUnlock, w.BOOL, w.HGLOBAL),
        (kernel.GlobalFree, w.HGLOBAL, w.HGLOBAL),
    ):  # fmt: skip
        function.restype, function.argtypes = result, arguments

    def put(kind: int, content: bytes) -> bool:
        memory = kernel.GlobalAlloc(0x0002, len(content))  # GMEM_MOVEABLE
        if not memory:
            return False
        ctypes.memmove(kernel.GlobalLock(memory), content, len(content))
        kernel.GlobalUnlock(memory)
        if user.SetClipboardData(kind, memory):
            return True  # the memory now belongs to the system
        kernel.GlobalFree(memory)
        return False

    # A clipboard opened without a window cannot be filled: this one is never shown.
    only_messages = w.HWND(-3)
    window = user.CreateWindowExW(0, "STATIC", None, 0, 0, 0, 0, 0, only_messages, None, None, None)
    try:
        for _ in range(20):  # another app may hold it for an instant
            if window and user.OpenClipboard(window):
                break
            time.sleep(0.05)
        else:
            raise SystemRefusal("the clipboard is not available")
        try:
            content = text.replace("\r\n", "\n").replace("\n", "\r\n") + "\0"
            done = (
                user.EmptyClipboard()
                and all(put(user.RegisterClipboardFormatW(mark), bytes(4)) for mark in KEEP_HERE)
                and put(13, content.encode("utf-16-le"))  # CF_UNICODETEXT
            )
        finally:
            user.CloseClipboard()
        if not done:
            raise SystemRefusal("the clipboard is not available")
    finally:
        user.DestroyWindow(window)


def linux_clipboard(text: str) -> None:
    """Through Qt, which draws the window. The page calls from another thread than the window's,
    and the clipboard belongs to that one."""
    from qtpy.QtWidgets import QApplication

    if QApplication.instance() is None:
        raise SystemRefusal("the clipboard is not available")
    done = Event()
    carrier().wanted.emit(text, done)
    if not done.wait(3):
        raise SystemRefusal("the clipboard is not available")


@cache
def carrier():
    from qtpy.QtCore import QMimeData, QObject, Qt, Signal, Slot
    from qtpy.QtWidgets import QApplication

    class Carrier(QObject):
        wanted = Signal(str, object)

        @Slot(str, object)
        def fill(self, text: str, done: Event) -> None:
            content = QMimeData()
            content.setText(text)
            content.setData(*SECRET)
            QApplication.clipboard().setMimeData(content)
            done.set()

    result = Carrier()
    result.moveToThread(QApplication.instance().thread())
    result.wanted.connect(result.fill, Qt.ConnectionType.QueuedConnection)
    return result


def alert(title: str, message: str) -> None:
    """When the window itself could not open: there is no Terminal to read."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)  # MB_ICONERROR
        return
    script = ("on run argv", "display alert (item 1 of argv) message (item 2 of argv) as critical")
    for command in (
        ["/usr/bin/osascript", *(f"-e{line}" for line in (*script, "end run")), title, message],
        ["kdialog", "--title", title, "--error", message],
        ["zenity", "--error", "--no-markup", f"--title={title}", f"--text={message}"],
        ["notify-send", title, message],
    ):
        if shutil.which(command[0]):
            subprocess.run(command, check=False, capture_output=True)
            return
    print(f"{title}: {message}", file=sys.stderr)


def check_web_view() -> None:
    """Without WebView2, pywebview would show the page in the engine of Internet Explorer."""
    if sys.platform == "win32":
        from webview.platforms import winforms

        if winforms.renderer == "mshtml":
            raise SystemRefusal("WebView2 is missing")
