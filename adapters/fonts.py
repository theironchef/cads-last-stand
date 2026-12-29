"""The corpus's font, for programs that take an installed font by name and no file.

    with fonts.session(): ...

On Windows the file is added for the signed-in session only (AddFontResourceExW), before the
program starts, and taken away again at the end: nothing is copied or written to the registry.
Elsewhere it does nothing: install corpus/fonts/last-stand.ttf by hand first.
"""
import contextlib
import os
import sys

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "corpus", "fonts")
NAMES = {"last-stand.ttf": "Last Stand"}


def path(name):
    """Where a recipe's font file is."""
    return os.path.join(FOLDER, name)


def need(items):
    """Stop here if a font file that the items' recipes name is missing: that is this copy of the
    corpus, not something a program refused."""
    for name in sorted({st["font"] for it in items for st in it["build"] if st["op"] == "text"}):
        if name not in NAMES or not os.path.isfile(path(name)):
            raise SystemExit("the font file %s is missing" % path(name))


@contextlib.contextmanager
def session():
    added = []
    if sys.platform == "win32":
        import ctypes
        gdi = ctypes.WinDLL("gdi32")
        for name in NAMES:
            if gdi.AddFontResourceExW(ctypes.c_wchar_p(path(name)), 0, None):
                added.append(name)
            else:
                raise SystemExit("Windows did not take the font file %s" % path(name))
        ctypes.WinDLL("user32").SendMessageTimeoutW(0xFFFF, 0x001D, 0, 0, 2, 1000, None)
    try:
        yield
    finally:
        for name in added:
            gdi.RemoveFontResourceExW(ctypes.c_wchar_p(path(name)), 0, None)
