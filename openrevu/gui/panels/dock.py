"""The side docks: tab strips, panel tabs and the order the panels are built in."""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets as W

from ...icons import tool_icon


class PanelDocksMixin:
    """Mixed into Main: dock and side-tab plumbing."""

    def _side_tabs(self):
        t = W.QTabWidget()
        t.setTabPosition(W.QTabWidget.West)
        t.setDocumentMode(True)
        t.setIconSize(QtCore.QSize(22, 22))
        return t

    def _add_panel(self, tabs, widget, name, icon_name):
        """Icon-only tab. The name is kept in the tab data and the tooltip."""
        # Qt turns the contents of a west-side tab 90 degrees counter-clockwise; turn the icon back so it reads upright
        i = tabs.addTab(widget, tool_icon(icon_name, rotate=90), "")
        tabs.setTabToolTip(i, name)
        tabs.tabBar().setTabData(i, name)
        return i

    @staticmethod
    def panel_name(tabs, i) -> str:
        return tabs.tabBar().tabData(i) or ""

    def _dock(self, title, widget, area):
        d = W.QDockWidget(title, self)
        d.setObjectName(title)
        d.setWidget(widget)
        d.setFeatures(W.QDockWidget.DockWidgetClosable | W.QDockWidget.DockWidgetMovable)
        self.addDockWidget(area, d)
        return d

    def _build_panels(self):
        # ---- left: Thumbnails, Bookmarks, Search, Layers
        self.left_tabs = self._side_tabs()
        self._build_thumbs_panel()
        self._build_bookmarks_panel()
        self._build_search_panel()
        self._build_layers_panel()
        self._build_sheets_panel()
        self.left_tabs.currentChanged.connect(lambda _i: self.refresh_sheets())
        self.left_dock = self._dock("Panels", self.left_tabs, QtCore.Qt.LeftDockWidgetArea)

        # ---- right: Properties, Tool Chest, Measurements
        self.right_tabs = self._side_tabs()
        self._build_properties_panel()
        self._build_chest_panel()
        self._build_measurements_panel()
        self.right_dock = self._dock("Properties and Tools", self.right_tabs, QtCore.Qt.RightDockWidgetArea)

        self._build_markups_list()
        self.resizeDocks([self.left_dock, self.right_dock], [230, 290], QtCore.Qt.Horizontal)
        self.resizeDocks([self.d_markups], [190], QtCore.Qt.Vertical)

    def show_panel(self, name: str):
        """Bring a panel to the front: Thumbnails, Bookmarks, Search, Layers, Properties, Tool Chest, Measurements."""
        for tabs, dock in ((self.left_tabs, self.left_dock), (self.right_tabs, self.right_dock)):
            for i in range(tabs.count()):
                if self.panel_name(tabs, i) == name:
                    dock.show()
                    tabs.setCurrentIndex(i)
                    return
        if name == "Markups List":
            self.d_markups.show()

    def _show_docks(self, on: bool):
        """Hide the panels on the start page; bring them back as they were when a document opens."""
        docks = (self.left_dock, self.right_dock, self.d_markups)
        if on:
            if getattr(self, "_saved_dock_vis", None):
                for d, vis in zip(docks, self._saved_dock_vis):
                    d.setVisible(vis)
                self._saved_dock_vis = None
        elif getattr(self, "_saved_dock_vis", None) is None:
            self._saved_dock_vis = [not d.isHidden() for d in docks]
            for d in docks:
                d.hide()
