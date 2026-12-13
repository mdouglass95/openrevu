"""A panel area: the panels that share one dock, the access bar that opens them and the header that names the open one.

One `PanelArea` is the single record of its panels (name, icon, widget). The access bar, the header's switcher menu
and `show` all read that list, so a panel added to an area shows up in all three."""
from __future__ import annotations

from dataclasses import dataclass

from PyQt5 import QtCore, QtWidgets as W

from ...icons import tool_icon
from ...theme import ICON_PX


@dataclass(frozen=True)
class Panel:
    name: str
    icon: str
    widget: W.QWidget


class PanelHeader(W.QWidget):
    """Replaces the dock title bar: the open panel's name in bold, a ▾ menu that switches panels, and a close button.
    It sits in the dock's title bar slot, so dragging it still moves the dock."""

    def __init__(self, area: "PanelArea"):
        super().__init__()
        self.setObjectName("panelHeader")
        self.setAttribute(QtCore.Qt.WA_StyledBackground)
        row = W.QHBoxLayout(self)
        row.setContentsMargins(8, 2, 2, 2)
        row.setSpacing(2)
        self.title = W.QLabel()
        self.title.setProperty("role", "panelTitle")
        self.switcher = W.QToolButton(text="▾", toolTip="Switch panel", popupMode=W.QToolButton.InstantPopup)
        self.switcher.setObjectName("panelSwitcher")
        self.menu = W.QMenu(self.switcher)
        self.switcher.setMenu(self.menu)
        self.close_button = W.QToolButton(icon=tool_icon("close"), toolTip="Close panel")
        self.close_button.setIconSize(QtCore.QSize(ICON_PX, ICON_PX))
        self.close_button.clicked.connect(area.dock.close)
        row.addWidget(self.title)
        row.addWidget(self.switcher)
        row.addStretch(1)
        row.addWidget(self.close_button)


class PanelArea(QtCore.QObject):
    """One dock with its access bar. Showing a panel opens the dock; clicking the open panel's icon closes it again,
    and the bar stays so that the panel can be reopened."""

    changed = QtCore.pyqtSignal()     # the open panel changed, or the dock was shown or hidden

    def __init__(self, main: W.QMainWindow, title: str, dock_area, bar_area):
        super().__init__(main)
        self.panels: list[Panel] = []
        self.stack = W.QStackedWidget()
        self.dock = W.QDockWidget(title, main)
        self.dock.setObjectName(title)      # the saved window layout finds the dock by this name
        self.dock.setWidget(self.stack)
        self.dock.setFeatures(W.QDockWidget.DockWidgetClosable | W.QDockWidget.DockWidgetMovable)
        self.header = PanelHeader(self)
        self.dock.setTitleBarWidget(self.header)
        main.addDockWidget(dock_area, self.dock)
        self.bar = W.QToolBar(f"{title} access bar", main)
        self.bar.setObjectName(f"{title} access bar")
        self.bar.setProperty("panelBar", True)
        self.bar.setMovable(False)
        self.bar.setFloatable(False)
        self.bar.setIconSize(QtCore.QSize(ICON_PX, ICON_PX))
        main.addToolBar(bar_area, self.bar)
        self._actions: dict[str, W.QAction] = {}
        self._group = W.QActionGroup(self)       # the switcher menu's check marks
        self.stack.currentChanged.connect(self._sync)
        self.dock.visibilityChanged.connect(self._sync)

    @property
    def current(self) -> str:
        """The name of the panel the area is set to, open or not."""
        i = self.stack.currentIndex()
        return self.panels[i].name if i >= 0 else ""

    def shown(self, name: str) -> bool:
        """The user's choice (isHidden), not isVisible: a window that is not on screen still counts as shown."""
        return self.current == name and not self.dock.isHidden()

    def has(self, name: str) -> bool:
        return name in self._actions

    def add(self, widget: W.QWidget, name: str, icon: str):
        self.panels.append(Panel(name, icon, widget))
        act = self.bar.addAction(tool_icon(icon), name)
        act.setCheckable(True)
        act.setToolTip(name)
        act.triggered.connect(lambda _=False, n=name: self.toggle(n))
        self._actions[name] = act
        pick = self.header.menu.addAction(tool_icon(icon), name)
        pick.setCheckable(True)
        pick.setActionGroup(self._group)
        pick.triggered.connect(lambda _=False, n=name: self.show(n))
        self.stack.addWidget(widget)         # the first panel added becomes the current one, and syncs

    def show(self, name: str):
        """Open the dock on panel `name`."""
        self.stack.setCurrentWidget(next(p.widget for p in self.panels if p.name == name))
        self.dock.show()
        self.dock.raise_()
        self._sync()

    def toggle(self, name: str):
        """The access bar's click: open the panel, or collapse the dock when that panel is already open."""
        if self.shown(name):
            self.dock.hide()
        else:
            self.show(name)

    def _sync(self, *_):
        cur = self.current
        self.header.title.setText(cur)
        for p in self.panels:
            self._actions[p.name].setChecked(self.shown(p.name))
        for pick in self._group.actions():
            pick.setChecked(pick.text() == cur)
        self.changed.emit()
