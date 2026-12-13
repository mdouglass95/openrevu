"""The look of the window: colour tokens, one stylesheet, one palette, one font size.

Every UI colour lives here as a named token, in a dark theme (the default, after Revu 21) and a light one.
`apply()` builds the Qt palette and the stylesheet from the tokens and sets them on the application.
Markup colours (swatches, annotation colours) are data, not theme, and stay where they are."""
from __future__ import annotations

import atexit
import shutil
import sys
import tempfile
from dataclasses import dataclass, fields
from pathlib import Path
from string import Template

from PyQt5 import QtCore, QtGui, QtWidgets as W

FONT_PT = 9
ICON_PX = 16          # toolbar glyph size
ROW_PX = 20           # list, tree and table rows
COLOUR_CHEVRON_PX = 14   # the strip a colour button keeps clear on its right for the chevron: its stylesheet padding and its swatch
DEFAULT = "dark"


@dataclass(frozen=True)
class Tokens:
    name: str
    window: str        # chrome: menu bar, toolbars, dock titles, status bar
    panel: str         # content: fields, lists, trees, tables
    raised: str        # buttons, menus, popups, hover fill, table headers
    border: str
    text: str
    muted: str         # secondary text, shortcuts, disabled
    accent: str        # selection, active highlight, measure tool glyphs
    accent_muted: str  # subtle fill for the checked tool
    on_accent: str     # text on accent and warning fills
    warning: str
    canvas: str        # the surround of the page


DARK = Tokens(name="dark", window="#2b2c2e", panel="#232426", raised="#38393c", border="#4b4d51",
              text="#e6e7e9", muted="#9a9da3", accent="#3b82d6", accent_muted="#34495f", on_accent="#ffffff",
              warning="#b35900", canvas="#47484b")
LIGHT = Tokens(name="light", window="#eceef1", panel="#ffffff", raised="#e0e4e9", border="#c2c7ce",
               text="#1f2328", muted="#646b73", accent="#1f6fc5", accent_muted="#cfe0f5", on_accent="#ffffff",
               warning="#b35900", canvas="#8c9096")
THEMES = {t.name: t for t in (DARK, LIGHT)}
_assets: dict[str, Path] = {}      # theme name -> folder with the arrow and close glyphs the stylesheet points at


def current() -> Tokens:
    """The active theme. The application property is the one record of it, so icons, canvases and stylesheet agree."""
    app = QtCore.QCoreApplication.instance()
    return THEMES.get(app.property("openrevu-theme") if app else None, THEMES[DEFAULT])


def _qcolor(c: str) -> QtGui.QColor:
    return QtGui.QColor(c)


def palette(t: Tokens) -> QtGui.QPalette:
    p = QtGui.QPalette()
    for role, colour in ((QtGui.QPalette.Window, t.window), (QtGui.QPalette.WindowText, t.text),
                         (QtGui.QPalette.Base, t.panel), (QtGui.QPalette.AlternateBase, t.window),
                         (QtGui.QPalette.Text, t.text), (QtGui.QPalette.Button, t.raised),
                         (QtGui.QPalette.ButtonText, t.text), (QtGui.QPalette.BrightText, t.text),
                         (QtGui.QPalette.ToolTipBase, t.raised), (QtGui.QPalette.ToolTipText, t.text),
                         (QtGui.QPalette.Highlight, t.accent), (QtGui.QPalette.HighlightedText, t.on_accent),
                         (QtGui.QPalette.Link, t.accent), (QtGui.QPalette.PlaceholderText, t.muted),
                         (QtGui.QPalette.Light, t.raised), (QtGui.QPalette.Midlight, t.border),
                         (QtGui.QPalette.Mid, t.border), (QtGui.QPalette.Dark, t.border),
                         (QtGui.QPalette.Shadow, t.border)):
        p.setColor(role, _qcolor(colour))
    for role in (QtGui.QPalette.WindowText, QtGui.QPalette.Text, QtGui.QPalette.ButtonText):
        p.setColor(QtGui.QPalette.Disabled, role, _qcolor(t.muted))
    return p


def _glyph(path: Path, colour: str, draw) -> None:
    """A small PNG the stylesheet uses as an arrow or a close mark."""
    img = QtGui.QImage(20, 20, QtGui.QImage.Format_ARGB32)       # drawn at 2x, shown at 10 px
    img.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(img)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    pen = QtGui.QPen(_qcolor(colour), 2.2, QtCore.Qt.SolidLine, QtCore.Qt.RoundCap, QtCore.Qt.RoundJoin)
    p.setPen(pen)
    draw(p)
    p.end()
    img.setDevicePixelRatio(1)
    img.save(str(path))


def _assets_for(t: Tokens) -> Path:
    """Draw the glyphs for a theme once per run, into a temporary folder removed at exit."""
    if t.name not in _assets:
        root = Path(tempfile.mkdtemp(prefix="openrevu-theme-"))
        atexit.register(shutil.rmtree, root, True)
        poly = QtGui.QPolygonF
        pt = QtCore.QPointF
        _glyph(root / "down.png", t.muted, lambda p: p.drawPolyline(poly([pt(5, 8), pt(10, 13), pt(15, 8)])))
        _glyph(root / "up.png", t.muted, lambda p: p.drawPolyline(poly([pt(5, 12), pt(10, 7), pt(15, 12)])))
        _glyph(root / "close.png", t.muted,
               lambda p: (p.drawLine(pt(5, 5), pt(15, 15)), p.drawLine(pt(15, 5), pt(5, 15))))
        _glyph(root / "float.png", t.muted,
               lambda p: (p.drawRect(QtCore.QRectF(4, 7, 9, 9)), p.drawPolyline(poly([pt(7, 5), pt(16, 5), pt(16, 13)]))))
        _assets[t.name] = root
    return _assets[t.name]


STYLESHEET = Template("""
QMainWindow, QDialog { background: $window; }
QToolTip { background: $raised; color: $text; border: 1px solid $border; padding: 2px 4px; }

QMenuBar { background: $window; border-bottom: 1px solid $border; }
QMenuBar::item { background: transparent; padding: 3px 9px; }
QMenuBar::item:selected, QMenuBar::item:pressed { background: $raised; }
QMenu { background: $raised; border: 1px solid $border; padding: 3px 0; }
QMenu::item { padding: 3px 26px 3px 8px; min-height: 16px; background: transparent; }
QMenu::item:selected { background: $accent; color: $on_accent; }
QMenu::item:disabled { color: $muted; background: transparent; }
QMenu::icon { padding-left: 4px; }
QMenu::indicator { width: 14px; height: 14px; padding-left: 4px; }
QMenu::separator { height: 1px; background: $border; margin: 3px 6px; }

QToolBar { background: $window; border: 0; padding: 2px 3px; spacing: 2px; }
QToolBar::separator { background: $border; width: 1px; margin: 4px 4px; }
QToolButton { background: transparent; border: 0; border-radius: 3px; padding: 2px; }
QToolButton:hover { background: $raised; }
QToolButton:pressed, QToolButton:checked { background: $accent_muted; }
QToolButton:checked:hover { background: $accent_muted; }
QToolButton[popupMode="1"] { padding-right: 12px; }
QToolButton#colourButton { background: transparent; border: 0; padding: 0 $chevron 0 0; }
QToolButton#colourButton:hover, QToolButton#colourButton:pressed { background: $raised; }
QToolButton#colourChip { border: 1px solid $border; border-radius: 0; padding: 0; }
QToolButton#colourChip:hover { border: 1px solid $accent; }
QToolBar#PropertiesBar QLabel { padding: 0 2px 0 8px; }
QLabel#barDocName { font-weight: 600; }
QToolButton::menu-button { border: 0; width: 12px; background: transparent; }
QToolButton::menu-arrow { image: url($assets/down.png); width: 8px; height: 8px; }
QToolButton::menu-indicator { image: url($assets/down.png); width: 8px; height: 8px; subcontrol-position: right center; }

QPushButton { background: $raised; border: 1px solid $border; border-radius: 3px; padding: 3px 10px; min-height: 16px; }
QPushButton:hover { border-color: $muted; }
QPushButton:pressed { background: $accent_muted; }
QPushButton:default, QPushButton:focus { border-color: $accent; }
QPushButton:disabled { color: $muted; }
QPushButton:flat { background: transparent; border: 0; }

QComboBox { combobox-popup: 0; background: $panel; border: 1px solid $border; border-radius: 3px;
            padding: 1px 6px; min-height: 18px; }
QComboBox:hover { border-color: $muted; }
QComboBox:focus, QComboBox:on { border-color: $accent; }
QComboBox:disabled { color: $muted; }
QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right; width: 16px; border: 0; }
QComboBox::down-arrow { image: url($assets/down.png); width: 8px; height: 8px; }
QComboBox QAbstractItemView { background: $raised; border: 1px solid $border; padding: 2px; outline: 0;
                              selection-background-color: $accent; selection-color: $on_accent; }
QComboBox QAbstractItemView::item:hover, QComboBox QAbstractItemView::item:selected { background: $accent; color: $on_accent; padding: 0; }

QLineEdit, QPlainTextEdit, QTextEdit { background: $panel; border: 1px solid $border; border-radius: 3px;
                                       padding: 1px 4px; selection-background-color: $accent; selection-color: $on_accent; }
QLineEdit { min-height: 18px; }
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus { border-color: $accent; }
QComboBox QLineEdit { border: 0; padding: 0; background: transparent; }

QSpinBox, QDoubleSpinBox { background: $panel; border: 1px solid $border; border-radius: 3px;
                           padding: 1px 16px 1px 4px; min-height: 18px;
                           selection-background-color: $accent; selection-color: $on_accent; }
QSpinBox:focus, QDoubleSpinBox:focus { border-color: $accent; }
QSpinBox::up-button, QDoubleSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right;
                                                 width: 14px; border: 0; background: transparent; }
QSpinBox::down-button, QDoubleSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right;
                                                     width: 14px; border: 0; background: transparent; }
QSpinBox::up-button:hover, QSpinBox::down-button:hover, QDoubleSpinBox::up-button:hover,
QDoubleSpinBox::down-button:hover { background: $raised; }
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url($assets/up.png); width: 7px; height: 7px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url($assets/down.png); width: 7px; height: 7px; }

QTabWidget::pane { border: 0; }
QTabBar { background: $window; }
QTabBar::tab { background: $window; color: $muted; padding: 4px 10px; border: 0; border-bottom: 2px solid transparent; }
QTabBar::tab:hover { background: $raised; color: $text; }
QTabBar::tab:selected { background: $panel; color: $text; border-bottom: 2px solid $accent; }
QTabBar::close-button { image: url($assets/close.png); subcontrol-position: right; border-radius: 3px; }
QTabBar::close-button:hover { background: $raised; }

QWidget#navigationBar { background: $window; border-top: 1px solid $border; }
QWidget#panelHeader { background: $window; border-bottom: 1px solid $border; }
QLabel[role="panelTitle"] { font-weight: 600; }
QToolButton#panelSwitcher { padding: 0 4px; color: $muted; }
QToolButton#panelSwitcher::menu-indicator { image: none; width: 0; }
QToolBar[panelBar="true"] { padding: 2px; spacing: 2px; }
QToolBar[panelBar="true"] QToolButton { padding: 5px; }
QStatusBar QToolBar[panelBar="true"] { padding: 0 2px; margin: 0; }
QStatusBar QToolBar[panelBar="true"] QToolButton { padding: 1px 4px; }
QPushButton#sectionHeader { background: transparent; border: 0; border-radius: 3px; padding: 2px 2px; text-align: left; font-weight: 600; }
QPushButton#sectionHeader:hover { background: $raised; }
QMainWindow::separator { background: $window; width: 3px; height: 3px; }

QAbstractItemView { background: $panel; border: 1px solid $border; outline: 0;
                    selection-background-color: $accent; selection-color: $on_accent; }
QTreeView::item, QTableView::item, QListView::item { min-height: $row; padding: 0 4px; }
QTreeView::item:hover, QListView::item:hover { background: $raised; }
QTreeView::item:selected, QTableView::item:selected, QListView::item:selected { background: $accent; color: $on_accent; }
QHeaderView::section { background: $raised; color: $text; padding: 2px 6px; border: 0;
                       border-right: 1px solid $border; border-bottom: 1px solid $border; min-height: 18px; }
QHeaderView::up-arrow { image: url($assets/up.png); width: 8px; height: 8px; }
QHeaderView::down-arrow { image: url($assets/down.png); width: 8px; height: 8px; }
QTableView { gridline-color: $border; }
QTableCornerButton::section { background: $raised; border: 0; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 0; }
QScrollBar::handle:vertical { background: $border; border-radius: 4px; min-height: 24px; margin: 1px; }
QScrollBar::handle:horizontal { background: $border; border-radius: 4px; min-width: 24px; margin: 1px; }
QScrollBar::handle:hover { background: $muted; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; border: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }

QStatusBar { background: $window; border-top: 1px solid $border; }
QStatusBar::item { border: 0; }
QStatusBar QLabel { padding: 0 8px; }
QPushButton#restrictedNotice { background: $warning; color: $on_accent; border: 0; border-radius: 0; padding: 0 10px; }

QLabel[role="muted"] { color: $muted; }
QLabel#startTitle { font-size: 24pt; font-weight: 600; }
QLabel#startSub { color: $muted; font-size: 11pt; }
QLabel#startTips { color: $muted; }
QPushButton#startAction { padding: 6px 18px; min-height: 22px; }
""")


def stylesheet(t: Tokens) -> str:
    tokens = {f.name: getattr(t, f.name) for f in fields(t)}
    return STYLESHEET.substitute(tokens, assets=_assets_for(t).as_posix(), row=f"{ROW_PX}px", chevron=f"{COLOUR_CHEVRON_PX}px")




class _Style(W.QProxyStyle):
    """Fusion, with compact table rows and menu mnemonics underlined only while Alt is held, as on Windows.

    Only styleHint and pixelMetric are overridden: Python overrides of polish or drawControl crashed the suite (#102).
    Row height is a metric because a stylesheet rule on QHeaderView also shrinks every column."""

    def __init__(self):
        super().__init__("Fusion")
        self.alt_held = False

    def styleHint(self, hint, option=None, widget=None, returnData=None):
        if hint == W.QStyle.SH_UnderlineShortcut:
            return int(self.alt_held)
        return super().styleHint(hint, option, widget, returnData)

    def pixelMetric(self, metric, option=None, widget=None):
        if metric == W.QStyle.PM_HeaderDefaultSectionSizeVertical:
            return ROW_PX
        return super().pixelMetric(metric, option, widget)


class _AppFilter(QtCore.QObject):
    """Application-wide hooks that the stylesheet cannot express.

    - Every plain QComboBox, including the ones QInputDialog builds, gets a styled delegate so its popup rows follow
      the stylesheet's padding and height.
    - Alt drives _Style's mnemonic underlines: on while Alt is held, kept while a menu opened from the keyboard is
      open or the menu bar has keyboard focus, off when that ends, on a mouse click, or when the application loses focus."""

    def __init__(self, style: _Style):
        super().__init__()
        self.style = style

    def eventFilter(self, obj, ev):
        kind = ev.type()
        if kind == QtCore.QEvent.Polish and isinstance(obj, W.QComboBox) and obj.metaObject().className() == "QComboBox":
            obj.setItemDelegate(W.QStyledItemDelegate(obj))
        elif kind == QtCore.QEvent.KeyPress:
            if ev.key() == QtCore.Qt.Key_Alt or ev.modifiers() & QtCore.Qt.AltModifier:
                self._show(True)
            else:
                QtCore.QTimer.singleShot(0, self._settle)  # Esc or an item key may end the menu session
        elif kind == QtCore.QEvent.KeyRelease and ev.key() == QtCore.Qt.Key_Alt:
            QtCore.QTimer.singleShot(0, self._settle)      # after Qt has opened or focused any menu for this key
        elif kind == QtCore.QEvent.Hide and isinstance(obj, W.QMenu):
            QtCore.QTimer.singleShot(0, self._settle)
        elif kind in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.ApplicationDeactivate):
            self._show(False)
        return False

    @staticmethod
    def _menu_open() -> bool:
        return (isinstance(W.QApplication.activePopupWidget(), W.QMenu)
                or isinstance(W.QApplication.focusWidget(), W.QMenuBar))

    def _settle(self):
        if self.style.alt_held and not self._menu_open():
            self._show(False)

    def _show(self, on: bool):
        if on == self.style.alt_held:
            return
        self.style.alt_held = on
        for w in W.QApplication.topLevelWidgets():
            if w.isVisible():
                for bar in w.findChildren(W.QMenuBar):
                    bar.update()
                if isinstance(w, W.QMenu):
                    w.update()


def platform_defaults(app: W.QApplication) -> None:
    """macOS draws menus natively, without the stylesheet, so theme-coloured icons can vanish there; Mac menus
    carry no icons anyway."""
    if sys.platform == "darwin":
        app.setAttribute(QtCore.Qt.AA_DontShowIconsInMenus, True)


_style: _Style | None = None          # module-level references keep the Python objects alive while Qt uses them
_app_filter: _AppFilter | None = None


def apply(app: W.QApplication, name: str = DEFAULT) -> Tokens:
    """Make `name` the look of the whole application. Calling it again with the same name does nothing."""
    t = THEMES.get(name, THEMES[DEFAULT])
    if not app.property("openrevu-style"):        # app.style() is a stylesheet wrapper once one is set
        global _style, _app_filter
        _style = _Style()
        app.setStyle(_style)
        _app_filter = _AppFilter(_style)
        app.installEventFilter(_app_filter)
        platform_defaults(app)
        app.setProperty("openrevu-style", True)
    if app.property("openrevu-theme") == t.name:
        return t
    app.setProperty("openrevu-theme", t.name)     # first: widgets read current() when the changes below reach them
    font = QtGui.QFont(app.font())
    font.setPointSizeF(FONT_PT)
    app.setFont(font)
    app.setPalette(palette(t))
    app.setStyleSheet(stylesheet(t))
    return t
