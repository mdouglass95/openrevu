"""PyQt5 application window, laid out after the Revu workflow:
start page, document tabs, tool-group toolbar, Properties toolbar, left/right panels, Markups List.

`Main` (window.py) is built from one mixin per area, each in its own module, so a change to one area stays there.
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
