"""PyQt5 application window, laid out after the Revu workflow:
start page, document tabs, tool-group toolbar, Properties toolbar, left/right panels, Markups List.

`Main` (window.py) is built from one mixin per area, so a change to one area stays in its module:

    window.py          the current document, document tabs, title, refresh, close, drag and drop
    menus.py           the menu bar
    main_toolbar.py    tool actions and groups, zoom, page navigation (tools.py holds the tool names and hints)
    properties_bar.py  the Properties toolbar: swatches, width, opacity, per-tool options
    statusbar.py       the status bar
    files.py           open, save, export, print, passwords, autosave, crash recovery
    edit.py            undo, redo, copy, paste, delete, context menus
    ops.py             document operations behind the Document menu (pages, headers, redaction, OCR, signing)
    panels/            dock plumbing, then one module each for Thumbnails, Bookmarks, Search, Layers, Sheets,
                       Tool Chest, Properties (and custom columns), and the Markups List with Measurements
    prefs.py, start_page.py, app.py    preferences, the start page, `main` and the self test

A mixin reaches the others through `self`. No module under this package may pass 600 lines (tests/test_gui_package.py).
"""
from .app import install_excepthook, main, selftest
from .ops import parse_pages
from .panels.properties import custom_text
from .prefs import Prefs
from .start_page import StartPage
from .tools import TOOL_GROUPS
from .window import Main

__all__ = ["Main", "Prefs", "StartPage", "TOOL_GROUPS", "custom_text", "install_excepthook", "main", "parse_pages",
           "selftest"]
