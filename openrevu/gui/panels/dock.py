"""The side and bottom panel areas, and the order the panels are built in."""
from __future__ import annotations

from PyQt5 import QtCore

from .area import AccessBars, PanelArea


class PanelDocksMixin:
    """Mixed into Main: the three panel areas (left, right, bottom) and their access bars."""

    def _build_panels(self):
        Qt = QtCore.Qt
        self.access_bars = AccessBars(self)
        self.left_panels = PanelArea(self, "Panels", Qt.LeftDockWidgetArea, self.access_bars)
        self.right_panels = PanelArea(self, "Properties and Tools", Qt.RightDockWidgetArea, self.access_bars)
        self.bottom_panels = PanelArea(self, "Markups List", Qt.BottomDockWidgetArea, self.access_bars)
        self.panel_areas = (self.left_panels, self.right_panels, self.bottom_panels)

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
        self.resizeDocks([self.left_panels.dock, self.right_panels.dock], [230, 290], QtCore.Qt.Horizontal)
        self.resizeDocks([self.bottom_panels.dock], [190], QtCore.Qt.Vertical)

    def _restore_layout(self, geometry, state):
        """Restore the window layout saved by an earlier run."""
        self.restoreGeometry(geometry)
        self.restoreState(state)
        self.access_bars.rehome()                  # the docks may sit in other areas than the defaults
        if all(a.dock.isHidden() for a in self.panel_areas):
            # An earlier version saved the layout on the start page, with every dock hidden: open at the default layout.
            for a in self.panel_areas:
                a.dock.show()
            self._default_dock_sizes()

    def show_panel(self, name: str) -> bool:
        """Bring a panel to the front, by the name its access bar shows. False when there is no such panel."""
        return any(area.show(name) for area in self.panel_areas)

    def _show_docks(self, on: bool):
        """Hide the panels and their bars on the start page; bring them back as they were when a document opens."""
        self.access_bars.set_visible(on)
        for a in self.panel_areas:
            a.resume() if on else a.suspend()

    def createPopupMenu(self):
        """The right-click menu of the tool bars and docks, without the access bars: they are always there."""
        menu = super().createPopupMenu()
        for bar in self.access_bars.bars.values():
            menu.removeAction(bar.toggleViewAction())
        return menu
