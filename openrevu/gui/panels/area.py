"""Panel areas and the access bars that open them.

A `PanelArea` is one dock with the panels that share it. Its `panels` dict is the single record of them: the access
bar's icon, the header's switcher entry and `show` all read it, so a panel added to an area shows up in all three.

The access bars belong to the window's dock areas, not to the panel areas. A panel area's icons sit in the bar of the
dock area its dock is in now, so moving a dock moves its icons."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from PyQt5 import QtCore, QtWidgets as W

from ...icons import tool_icon
from ...theme import ICON_PX

Qt = QtCore.Qt


@dataclass
class Panel:
    widget: W.QWidget
    bar_action: W.QAction            # the icon in the access bar
    menu_action: W.QAction           # the entry in the header's switcher menu
    on_shown: Callable[[], None] | None = None     # called when the panel becomes shown, not on each change around it
    was_shown: bool = field(default=False, init=False)


class PanelHeader(W.QWidget):
    """Replaces the dock title bar: the open panel's name in bold, a ▾ menu that switches panels, and a close button.
    It sits in the dock's title bar slot, so dragging it still moves the dock."""

    def __init__(self, close: Callable[[], None]):
        super().__init__()
        self.setObjectName("panelHeader")
        self.setAttribute(Qt.WA_StyledBackground)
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
        self.close_button.clicked.connect(lambda _=False: close())
        row.addWidget(self.title)
        row.addWidget(self.switcher)
        row.addStretch(1)
        row.addWidget(self.close_button)


class AccessBars:
    """One flat icon bar for each dock area (left, right, bottom). The left and right bars are tool bars at the window
    edges. The bottom bar is not in the tool bar area: the status bar row holds it (see StatusBarMixin), so that it
    spends no row of its own. Nobody can hide a bar, so no panel is out of reach."""

    def __init__(self, main: W.QMainWindow):
        self.areas: list[PanelArea] = []
        self.bars: dict[int, W.QToolBar] = {}
        for dock_area, toolbar_area, name in ((Qt.LeftDockWidgetArea, Qt.LeftToolBarArea, "Left"),
                                              (Qt.RightDockWidgetArea, Qt.RightToolBarArea, "Right"),
                                              (Qt.BottomDockWidgetArea, None, "Bottom")):
            bar = W.QToolBar(f"{name} access bar")
            bar.setObjectName(f"{name} access bar")
            bar.setProperty("panelBar", True)
            bar.setMovable(False)
            bar.setFloatable(False)
            bar.setIconSize(QtCore.QSize(ICON_PX, ICON_PX))
            if toolbar_area is not None:
                main.addToolBar(toolbar_area, bar)
            self.bars[dock_area] = bar
        self._visible = True

    def rehome(self):
        """Put each panel area's icons in the bar of the dock area its dock is in."""
        for bar in self.bars.values():
            for act in bar.actions():
                bar.removeAction(act)
                if act.isSeparator():
                    act.deleteLater()
        for area in self.areas:
            bar = self.bars[area.home]
            if bar.actions():
                bar.addSeparator()
            bar.addActions([p.bar_action for p in area.panels.values()])
        self._show()

    def set_visible(self, on: bool):
        """The start page has no panels, so no bars."""
        self._visible = on
        self._show()

    def _show(self):
        for bar in self.bars.values():
            bar.setVisible(self._visible and bool(bar.actions()))


class PanelArea(QtCore.QObject):
    """One dock with its panels. Showing a panel opens the dock; clicking the open panel's icon closes it again, and
    the access bar stays so that the panel can be reopened."""

    def __init__(self, main: W.QMainWindow, title: str, dock_area, bars: AccessBars):
        super().__init__(main)
        self.main, self.bars = main, bars
        self.panels: dict[str, Panel] = {}
        self._home = dock_area
        self._open_before_suspend: bool | None = None
        self.stack = W.QStackedWidget()
        self.dock = W.QDockWidget(title, main)
        self.dock.setObjectName(title)      # the saved window layout finds the dock by this name
        self.dock.setWidget(self.stack)
        self.dock.setFeatures(W.QDockWidget.DockWidgetClosable | W.QDockWidget.DockWidgetMovable)
        # only the areas with an access bar: a dock at the top would have nowhere to put its icons
        self.dock.setAllowedAreas(Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea | Qt.BottomDockWidgetArea)
        self.header = PanelHeader(self.dock.close)
        self.dock.setTitleBarWidget(self.header)
        main.addDockWidget(dock_area, self.dock)
        bars.areas.append(self)
        self.stack.currentChanged.connect(self._sync)
        self.dock.visibilityChanged.connect(self._sync)
        self.dock.dockLocationChanged.connect(lambda _area: bars.rehome())

    @property
    def home(self):
        """The dock area the dock sits in, and so the bar its icons are in. A floating dock keeps its last one, and so
        does a dock in an area with no bar: the user cannot drop one at the top, but a layout saved before the access
        bars can put one there."""
        where = self.main.dockWidgetArea(self.dock)
        if where in self.bars.bars:
            self._home = where
        return self._home

    @property
    def current(self) -> str:
        """The name of the panel the area is set to, open or not."""
        widget = self.stack.currentWidget()
        return next((name for name, p in self.panels.items() if p.widget is widget), "")

    def shown(self, name: str) -> bool:
        """The user's choice (isHidden), not isVisible: a window that is not on screen still counts as shown."""
        return self.current == name and not self.dock.isHidden()

    def add(self, widget: W.QWidget, name: str, icon: str, on_shown: Callable[[], None] | None = None):
        bar_action = W.QAction(tool_icon(icon), name, self)
        bar_action.setCheckable(True)
        bar_action.setToolTip(name)
        bar_action.triggered.connect(lambda _=False: self.toggle(name))
        menu_action = self.header.menu.addAction(tool_icon(icon), name)
        menu_action.setCheckable(True)
        menu_action.triggered.connect(lambda _=False: self.show(name))
        panel = self.panels[name] = Panel(widget, bar_action, menu_action)
        self.stack.addWidget(widget)         # the first panel added becomes the current one, and syncs
        panel.on_shown = on_shown            # set after that sync, so that building an area calls no hook
        self.bars.rehome()

    def show(self, name: str) -> bool:
        """Open the dock on panel `name`. False when this area has no such panel."""
        panel = self.panels.get(name)
        if panel is None:
            return False
        self.stack.setCurrentWidget(panel.widget)
        self.dock.show()
        self.dock.raise_()
        self._sync()
        return True

    def toggle(self, name: str):
        """The access bar's click: open the panel, or collapse the dock when that panel is already open."""
        if self.shown(name):
            self.dock.hide()
        else:
            self.show(name)

    def suspend(self):
        """Hide the dock for the start page, and remember whether it was open."""
        if self._open_before_suspend is None:
            self._open_before_suspend = not self.dock.isHidden()
            self.dock.hide()

    def resume(self):
        """Bring the dock back as it was before `suspend`."""
        if self._open_before_suspend is not None:
            self.dock.setVisible(self._open_before_suspend)
            self._open_before_suspend = None

    def _sync(self, *_):
        cur = self.current
        self.header.title.setText(cur)
        became_shown = []
        for name, p in self.panels.items():
            shown = self.shown(name)
            p.bar_action.setChecked(shown)
            p.menu_action.setChecked(name == cur)
            if shown and not p.was_shown and p.on_shown:
                became_shown.append(p.on_shown)
            p.was_shown = shown
        for hook in became_shown:
            hook()
