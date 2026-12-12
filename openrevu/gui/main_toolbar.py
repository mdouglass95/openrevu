"""The main toolbar: tool actions and groups, zoom and page navigation."""
from __future__ import annotations

from PyQt5 import QtCore, QtGui, QtWidgets as W

from .. import theme
from ..canvas import PX_PER_PT, ZOOM_MAX_PCT, ZOOM_MIN_PCT
from ..icons import tool_icon
from .tools import LABELS, PERSISTENT_TOOLS, SHORTCUTS, TOOL_GROUPS, TOOL_HINTS

ZOOMS = [25, 50, 75, 100, 125, 150, 200, 300, 400]


class MainToolbarMixin:
    """Mixed into Main: the main toolbar and tool selection."""

    def _make_tool_action(self, name: str) -> W.QAction:
        label = LABELS.get(name, name)
        a = W.QAction(tool_icon(name), label, self)
        a.setCheckable(True)
        tip = TOOL_HINTS.get(name, "")
        key = SHORTCUTS.get(name)
        if key:
            a.setShortcut(QtGui.QKeySequence(key))
        a.setToolTip(f"{label}" + (f" ({key})" if key else "") + (f"\n{tip}" if tip else ""))
        a.triggered.connect(lambda _=False, n=name: self.set_tool(n))
        self.addAction(a)  # keeps the shortcut active even when the drop-down menu is closed
        return a

    def _build_toolbars(self):
        self.tool_group = W.QActionGroup(self)
        self.tool_actions: dict[str, W.QAction] = {}
        self.group_buttons: dict[str, W.QToolButton] = {}
        self.tool_to_group: dict[str, str] = {}
        self._build_main_toolbar()
        self.addToolBarBreak()
        self._build_properties_bar()

    def _build_main_toolbar(self):
        tb = self.addToolBar("Main")
        tb.setObjectName("Main")
        tb.setMovable(False)
        tb.setIconSize(QtCore.QSize(theme.ICON_PX, theme.ICON_PX))
        for icon, text, fn, tip in (("open", "Open", self.open_dialog, "Open (Ctrl+O)"),
                                    ("save", "Save", self.save, "Save (Ctrl+S)")):
            a = tb.addAction(tool_icon(icon), text)
            a.setToolTip(tip)
            a.triggered.connect(lambda _=False, f=fn: f())
        tb.addSeparator()
        ua = tb.addAction(tool_icon("undo"), "Undo")
        ua.setToolTip("Undo (Ctrl+Z)")
        ua.triggered.connect(lambda: self.undo())
        ra = tb.addAction(tool_icon("redo"), "Redo")
        ra.setToolTip("Redo (Ctrl+Y)")
        ra.triggered.connect(lambda: self.redo())
        tb.addSeparator()
        for name in ("Select", "Pan"):
            a = self._make_tool_action(name)
            self.tool_group.addAction(a)
            self.tool_actions[name] = a
            tb.addAction(a)
        self.tool_actions["Select"].setChecked(True)
        tb.addSeparator()
        for title, names in TOOL_GROUPS.items():
            btn = W.QToolButton()
            btn.setPopupMode(W.QToolButton.MenuButtonPopup)
            btn.setToolButtonStyle(QtCore.Qt.ToolButtonIconOnly)
            btn.setIconSize(tb.iconSize())
            menu = W.QMenu(btn)
            for n in names:
                a = self._make_tool_action(n)
                self.tool_group.addAction(a)
                self.tool_actions[n] = a
                self.tool_to_group[n] = title
                menu.addAction(a)
            btn.setMenu(menu)
            btn.setDefaultAction(self.tool_actions[names[0]])
            btn.setToolTip(f"{title}: click to use the current tool, or open the list.")
            self.group_buttons[title] = btn
            tb.addWidget(btn)
        tb.addSeparator()
        # zoom
        zo = tb.addAction(tool_icon("zoom-out"), "Zoom out")
        zo.setToolTip("Zoom out (Ctrl+-)")
        zo.triggered.connect(lambda: self.cv and self.cv.set_zoom(self.cv.zoom / 1.25))
        self.zoom_box = W.QComboBox(editable=True)
        self.zoom_box.setFixedWidth(84)
        self.zoom_box.addItems([f"{z}%" for z in ZOOMS])
        self.zoom_box.setCurrentText("100%")
        self.zoom_box.activated.connect(lambda _i: self._zoom_from_box())
        self.zoom_box.lineEdit().editingFinished.connect(self._zoom_from_box)
        tb.addWidget(self.zoom_box)
        zi = tb.addAction(tool_icon("zoom-in"), "Zoom in")
        zi.setToolTip("Zoom in (Ctrl+=)")
        zi.triggered.connect(lambda: self.cv and self.cv.set_zoom(self.cv.zoom * 1.25))
        for text, icon, tip, fn in (("Fit width", "fit-width", "Fit width (Ctrl+0)", lambda: self.cv and self.cv.fit_width()),
                                    ("Fit page", "fit-page", "Fit page (Ctrl+9)", lambda: self.cv and self.cv.fit_page())):
            a = tb.addAction(tool_icon(icon), text)
            a.setToolTip(tip)
            a.triggered.connect(lambda _=False, f=fn: f())
        tb.addSeparator()
        # page navigation
        pv = tb.addAction(tool_icon("page-up"), "Previous page")
        pv.setToolTip("Previous page (PgUp)")
        pv.triggered.connect(lambda: self.cv and self.cv.goto_page(self.cv.current_page() - 1))
        self.page_spin = W.QSpinBox(minimum=1, maximum=1)
        self.page_spin.setFixedWidth(64)
        self.page_lbl = W.QLabel(" / 0 ")
        tb.addWidget(self.page_spin)
        tb.addWidget(self.page_lbl)
        nx = tb.addAction(tool_icon("page-down"), "Next page")
        nx.setToolTip("Next page (PgDown)")
        nx.triggered.connect(lambda: self.cv and self.cv.goto_page(self.cv.current_page() + 1))
        self.page_spin.editingFinished.connect(lambda: self.cv and self.cv.goto_page(self.page_spin.value() - 1))

    def _sync_nav(self, zoom_pct: int, page: int, page_count: int):
        """Show the current zoom and page (0-based) in the toolbar without firing their edit signals."""
        self.zoom_box.blockSignals(True)
        self.zoom_box.setCurrentText(f"{zoom_pct}%")
        self.zoom_box.blockSignals(False)
        self.page_spin.blockSignals(True)
        self.page_spin.setMaximum(max(1, page_count))
        self.page_spin.setValue(page + 1)
        self.page_spin.blockSignals(False)
        self.page_lbl.setText(f" / {page_count} ")

    def _zoom_from_box(self):
        if not self.cv:
            return
        try:
            pct = float(self.zoom_box.currentText().strip().rstrip("%"))
        except ValueError:
            return self._update_status_widgets()
        self.cv.set_zoom(max(ZOOM_MIN_PCT, min(ZOOM_MAX_PCT, pct)) / 100 * PX_PER_PT)

    def set_tool(self, name, announce=True):
        if name in self.tool_actions:
            self.tool_actions[name].setChecked(True)
        grp = self.tool_to_group.get(name)
        if grp:
            self.group_buttons[grp].setDefaultAction(self.tool_actions[name])
        for cv in self._canvases():
            cv.set_tool(name)
        self._show_tool_options(name)
        if announce:  # a silent switch keeps the result message of the tool that just finished
            hint = TOOL_HINTS.get(name, "")
            self.statusBar().showMessage(f"{LABELS.get(name, name)}. {hint}".strip())

    def _tool_done(self):
        """After a markup is placed, go back to Select (as in Revu) unless the tool is kept."""
        cv = self.cv
        if cv and cv.tool not in PERSISTENT_TOOLS and not self.act_keep.isChecked():
            self.set_tool("Select", announce=False)
