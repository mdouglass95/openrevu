"""The side and bottom panel areas, and the order the panels are built in."""
from __future__ import annotations

from PyQt5 import QtCore

from .area import PanelArea


class PanelDocksMixin:
    """Mixed into Main: the three panel areas (left, right, bottom)."""

    def _build_panels(self):
        Qt = QtCore.Qt
        self.left_panels = PanelArea(self, "Panels", Qt.LeftDockWidgetArea, Qt.LeftToolBarArea)
        self.right_panels = PanelArea(self, "Properties and Tools", Qt.RightDockWidgetArea, Qt.RightToolBarArea)
        self.bottom_panels = PanelArea(self, "Markups List", Qt.BottomDockWidgetArea, Qt.BottomToolBarArea)
        self.panel_areas = (self.left_panels, self.right_panels, self.bottom_panels)
        self.left_dock, self.right_dock, self.d_markups = (a.dock for a in self.panel_areas)

        # ---- left: Thumbnails, Bookmarks, Search, Layers, Sheets
        self._build_thumbs_panel()
        self._build_bookmarks_panel()
        self._build_search_panel()
        self._build_layers_panel()
        self._build_sheets_panel()
        self.left_panels.changed.connect(self.refresh_sheets)

        # ---- right: Properties, Tool Chest, Measurements
        self._build_properties_panel()
        self._build_chest_panel()
        self._build_measurements_panel()

        # ---- bottom: Markups List
        self._build_markups_list()
        self.resizeDocks([self.left_dock, self.right_dock], [230, 290], QtCore.Qt.Horizontal)
        self.resizeDocks([self.d_markups], [190], QtCore.Qt.Vertical)

    def show_panel(self, name: str):
        """Bring a panel to the front: Thumbnails, Bookmarks, Search, Layers, Sheets, Properties, Tool Chest,
        Measurements, Markups List."""
        for area in self.panel_areas:
            if area.has(name):
                return area.show(name)

    def _show_docks(self, on: bool):
        """Hide the panels on the start page; bring them back as they were when a document opens."""
        areas = self.panel_areas
        for a in areas:
            a.bar.setVisible(on)
        if on:
            if getattr(self, "_saved_dock_vis", None):
                for a, vis in zip(areas, self._saved_dock_vis):
                    a.dock.setVisible(vis)
                self._saved_dock_vis = None
        elif getattr(self, "_saved_dock_vis", None) is None:
            self._saved_dock_vis = [not a.dock.isHidden() for a in areas]
            for a in areas:
                a.dock.hide()
