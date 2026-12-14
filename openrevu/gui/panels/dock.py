"""The side and bottom panels, and the order the panels are built in."""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets as W

from .panel_docks import PanelDocks

# The version of the saved window layout. A layout saved with another version is refused, and the window opens at the
# default layout: version 0 had one dock for each side, named after the side, not after the panel.
LAYOUT_VERSION = 1


class PanelDocksMixin:
    """Mixed into Main: the panels, one dock each, and their access bars."""

    def _build_panels(self):
        self.panels = PanelDocks(self)

        # ---- left: Thumbnails, Bookmarks, Search, Layers, Sheets
        self._build_thumbs_panel()
        self._build_bookmarks_panel()
        self._build_search_panel()
        self._build_layers_panel()
        self._build_sheets_panel()

        # ---- right: Properties, Tool Chest, Measurements
        self._build_properties_panel()
        self._build_chest_panel()
        self._build_measurements_panel()

        # ---- bottom: Markups List
        self._build_markups_list()
        self._default_dock_sizes()

    def _default_dock_sizes(self):
        dock = self.panels.dock
        self.resizeDocks([dock("Thumbnails"), dock("Properties")], [230, 290], QtCore.Qt.Horizontal)
        self.resizeDocks([dock("Markups List")], [190], QtCore.Qt.Vertical)

    def _restore_layout(self, geometry, state):
        """Restore the window layout saved by an earlier run."""
        self.restoreGeometry(geometry)
        if self.restoreState(state, LAYOUT_VERSION):
            self.panels.settle()

    def _save_layout(self):
        """Save the window layout for the next run: the one the user had, not the start page's, which hides the panels."""
        self.prefs.set("geometry", self.saveGeometry())
        self._show_docks(True)
        self.prefs.set("state", self.saveState(LAYOUT_VERSION))

    def show_panel(self, name: str) -> bool:
        """Bring a panel to the front, by the name its access bar shows. False when there is no such panel."""
        return self.panels.show(name)

    def _show_docks(self, on: bool):
        """Hide the panels and their bars on the start page; bring them back as they were when a document opens."""
        self.panels.resume() if on else self.panels.suspend()

    def createPopupMenu(self):
        """The right-click menu of the tool bars and docks. The access bars are always there, so they are not listed.
        A panel's entry opens it the way its icon does, so that its side still shows one panel."""
        menu = super().createPopupMenu()
        for bar in self.panels.bars.values():
            menu.removeAction(bar.toggleViewAction())
        for name, panel in self.panels.panels.items():
            entry = W.QAction(name, menu, checkable=True, checked=self.panels.shown(name))
            entry.triggered.connect(lambda _=False, n=name: self.panels.toggle(n))
            menu.insertAction(panel.dock.toggleViewAction(), entry)
            menu.removeAction(panel.dock.toggleViewAction())
        return menu
