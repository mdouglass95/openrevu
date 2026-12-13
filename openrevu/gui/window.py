"""The main window: the current document, the document tabs, refresh, close and drag and drop.
Main is built from one mixin per area; each area lives in its own module."""
from __future__ import annotations

import os

from PyQt5 import QtCore, QtWidgets as W

from .. import recovery, theme
from ..canvas import Canvas
from ..core import Document
from .edit import EditMixin
from .files import FilesMixin, SIGNED_NOTICE
from .main_toolbar import MainToolbarMixin
from .menus import MenusMixin
from .navigation_bar import NavigationBar
from .ops import DocumentOps, ERRORS
from .panels.bookmarks import BookmarksPanelMixin
from .panels.dock import PanelDocksMixin
from .panels.layers import LayersPanelMixin
from .panels.markups_list import MarkupsListPanelMixin
from .panels.properties import PropertiesPanelMixin
from .panels.search import SearchPanelMixin
from .panels.sheets import SheetsPanelMixin
from .panels.thumbnails import ThumbnailsPanelMixin
from .panels.tool_chest import ToolChestPanelMixin
from .prefs import Prefs
from .properties_bar import PropertiesBarMixin
from .start_page import StartPage
from .statusbar import StatusBarMixin


class Main(
    MenusMixin, MainToolbarMixin, PropertiesBarMixin, StatusBarMixin, FilesMixin, EditMixin,
    PanelDocksMixin, ThumbnailsPanelMixin, BookmarksPanelMixin, SearchPanelMixin, LayersPanelMixin,
    SheetsPanelMixin, ToolChestPanelMixin, PropertiesPanelMixin, MarkupsListPanelMixin, DocumentOps,
    W.QMainWindow,
):
    _autosave_done = QtCore.pyqtSignal(str, object, object)   # from the writer thread: id, revision (None: cancelled), error

    def __init__(self, path=None, prefs=None):
        super().__init__()
        self.setWindowTitle("OpenRevu")
        self.resize(1480, 920)
        self.prefs = prefs or Prefs()
        theme.apply(W.QApplication.instance(), self.prefs.get("theme", theme.DEFAULT))
        self.clipboard: dict | None = None
        self.tabs = W.QTabWidget(documentMode=True, tabsClosable=True, movable=True)
        self.start = StartPage(self.prefs)
        self.stack = W.QStackedWidget()
        self.stack.addWidget(self.start)
        self.stack.addWidget(self.tabs)
        self.nav_bar = NavigationBar()
        centre = W.QWidget()
        column = W.QVBoxLayout(centre)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.stack, 1)
        column.addWidget(self.nav_bar)           # under the workspace, above the bottom panel
        self.setCentralWidget(centre)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._tab_changed)
        self.start.open_requested.connect(self.open_dialog)
        self.start.images_requested.connect(self.new_from_images)
        self.start.file_requested.connect(self.open)
        self._build_panels()
        self._build_menus()
        self._build_toolbars()
        self._build_statusbar()
        self.setAcceptDrops(True)
        g, s = self.prefs.get("geometry"), self.prefs.get("state")
        if g and s:
            self._restore_layout(g, s)
        self._sync_central()
        self.statusBar().showMessage("Open a PDF to begin (Ctrl+O)")
        self._autosave_rev: dict = {}           # document id -> the revision that was last written
        self._autosave_busy: set = set()        # ids of documents whose snapshot is being written in the background
        self._autosave_more = False             # a tick stopped early: go on when the running write ends
        self._autosave_done.connect(self._autosave_finished, QtCore.Qt.QueuedConnection)
        self._autosave_retry = QtCore.QTimer(self, singleShot=True)     # a tick put off by a pressed mouse button
        self._autosave_retry.timeout.connect(self.autosave_now)
        self.autosave_timer = QtCore.QTimer(self)
        self.autosave_timer.timeout.connect(self.autosave_now)
        self.autosave_timer.start(int(float(os.environ.get("OPENREVU_AUTOSAVE_SECONDS", "60")) * 1000))
        if path:
            self.open(path)

    @property
    def cv(self) -> Canvas | None:
        w = self.tabs.currentWidget()
        return w if isinstance(w, Canvas) else None

    @property
    def doc(self) -> Document | None:
        return self.cv.doc if self.cv else None

    def _canvases(self):
        """Every open document's canvas, in tab order."""
        for i in range(self.tabs.count()):
            w = self.tabs.widget(i)
            if isinstance(w, Canvas):
                yield w

    def _need_doc(self) -> bool:
        if not self.cv:
            self.statusBar().showMessage("No document is open.")
        return self.cv is not None

    def _run(self, fn, *a, structural=False, msg=None, **kw):
        """Run a document operation. Show errors in a dialog and refresh the window."""
        gen = self.cv.doc.generation
        try:
            r = fn(*a, **kw)
        except ERRORS as e:
            W.QMessageBox.warning(self, "OpenRevu", str(e))
            if self.cv.doc.generation != gen:      # the failed operation was rolled back: the page objects are new
                self.cv.reload()
                self._after_change()
            return None
        if structural:
            self.cv.reload()
        else:
            self.cv.invalidate()
        self._after_change()
        if msg:
            self.statusBar().showMessage(msg)
        return True if r is None else r

    def _sync_central(self):
        """The start page with no document open, the document tabs otherwise."""
        has_doc = bool(self.tabs.count())
        self._bar_for_document(has_doc)
        self.nav_bar.setVisible(has_doc)
        self._show_docks(has_doc)
        if has_doc:
            self.stack.setCurrentIndex(1)
        else:
            self.stack.setCurrentIndex(0)
            self.start.refresh()
            self.setWindowTitle("OpenRevu")

    def _selection_changed(self):
        """The selected markup changed, or may have: show it in the Properties panel and the Properties toolbar."""
        self._load_props()
        try:
            self._sync_props_bar(self._selected())
        except Exception:      # same tolerance as _load_props: the markup can be gone after an undo
            pass

    def set_theme(self, name: str):
        """Switch the whole window to a theme and remember the choice for the next start."""
        t = theme.apply(W.QApplication.instance(), name)
        self.prefs.set("theme", t.name)
        self.theme_actions[t.name].setChecked(True)

    def _attach(self, d: Document, title):
        cv = Canvas(d)
        d.recovery_id = recovery.new_id()
        cv.status.connect(self.statusBar().showMessage)
        cv.changed.connect(self._after_change)
        cv.selection_changed.connect(self._selection_changed)
        cv.page_changed.connect(lambda _i: self._update_status_widgets())
        cv.zoom_changed.connect(lambda _z: self._update_status_widgets())
        cv.history_changed.connect(self._update_status_widgets)
        cv.cursor_moved.connect(self._show_cursor)
        cv.cursor_left.connect(lambda: self.lbl_coords.setText(""))
        cv.tool_done.connect(self._tool_done)
        cv.context_requested.connect(self._canvas_menu)
        self._give_canvas_the_bar_settings(cv)
        cv.set_tool(next((n for n, a in self.tool_actions.items() if a.isChecked()), "Select"))
        i = self.tabs.addTab(cv, title)
        self.tabs.setCurrentIndex(i)
        self._sync_central()
        self.refresh_all()
        QtCore.QTimer.singleShot(0, cv.fit_width)  # start at page width, like Revu
        self.statusBar().showMessage(f"{title}: {d.page_count} page(s). "
                                     + (SIGNED_NOTICE if d.signed else "Pick a tool from the toolbar."))

    def close_tab(self, i):
        if i < 0:
            return
        cv = self.tabs.widget(i)
        if cv.doc.modified:
            r = W.QMessageBox.question(self, "Unsaved changes", "Save changes before you close?",
                                       W.QMessageBox.Save | W.QMessageBox.Discard | W.QMessageBox.Cancel)
            if r == W.QMessageBox.Cancel:
                return
            if r == W.QMessageBox.Save and not self._save(cv.doc):
                return
        recovery.remove(cv.doc.recovery_id)       # saved or discarded on purpose: no snapshot is needed
        self._autosave_rev.pop(cv.doc.recovery_id, None)
        self.tabs.removeTab(i)
        cv.deleteLater()
        self._sync_central()
        if not self.tabs.count():
            self._tab_changed(-1)

    def closeEvent(self, ev):
        while self.tabs.count():
            n = self.tabs.count()
            self.close_tab(0)
            if self.tabs.count() == n:
                return ev.ignore()
        recovery.wait()                         # no write may still be running when the app quits
        self.prefs.set("geometry", self.saveGeometry())
        self._show_docks(True)                  # closing the tabs hid the panels: save the layout the user had
        self.prefs.set("state", self.saveState())
        ev.accept()

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        for u in ev.mimeData().urls():
            if u.toLocalFile().lower().endswith(".pdf"):
                self.open(u.toLocalFile())

    def _selected(self):
        return self.cv.selected if self.cv else None

    def _tab_changed(self, _i):
        self.refresh_all()

    def _after_change(self):
        if self.doc:
            self.act_arch.setChecked(self.doc.unit_style == "feet-inches")  # undo and redo can change the style
        self.refresh_sheets()
        self.refresh_markups()
        self._selection_changed()
        self._update_status_widgets()
        if self.cv:
            self.tabs.setTabText(self.tabs.currentIndex(), self._title())

    def _title(self):
        d = self.doc
        if d and d.path:
            name = os.path.basename(d.path)
        elif d and d.suggested_path:
            name = os.path.basename(d.suggested_path) + " (recovered)"     # restored after a crash, not saved yet
        else:
            name = "Untitled"
        return ("*" if d.modified else "") + name

    def refresh_all(self):
        self.refresh_markups()
        self.refresh_thumbs()
        self.refresh_toc()
        self.refresh_layers()
        self.refresh_sheets()
        self._selection_changed()
        self._update_status_widgets()
        d = self.doc
        self.act_arch.setChecked(bool(d) and d.unit_style == "feet-inches")
        self.setWindowTitle(f"OpenRevu — {d.path}" if d and d.path else "OpenRevu")
