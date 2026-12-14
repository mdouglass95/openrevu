"""The panel docks and the access bars that open them.

Every panel has a dock of its own. Each side of the window
(left, right, bottom) has an access bar with the icons of the panels on that side, and shows one docked panel at a time:
opening a panel, or dropping an open one on a side, closes the other panel docked there. A floating panel takes no room
on a side and counts on none."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PyQt5 import QtCore, QtWidgets as W

from ...icons import tool_icon
from ...theme import ICON_PX

Qt = QtCore.Qt
SIDES = Qt.LeftDockWidgetArea | Qt.RightDockWidgetArea | Qt.BottomDockWidgetArea    # the dock areas with an access bar


@dataclass
class Panel:
    name: str
    dock: W.QDockWidget
    bar_action: W.QAction
    side: Qt.DockWidgetArea          # the bar its icon is in: the last side with a bar that it was docked on
    on_shown: Callable[[], None] | None = None     # called when the panel becomes shown, not on each change around it
    was_shown: bool = False


class PanelHeader(W.QWidget):
    """Replaces the dock title bar: the panel's name in bold, a ▾ menu of the panels on the same side, and a close
    button. It sits in the dock's title bar slot, so dragging it still moves the dock."""

    def __init__(self, name: str, close: Callable[[], None], fill_menu: Callable[[W.QMenu], None]):
        super().__init__()
        self.setObjectName("panelHeader")
        self.setAttribute(Qt.WA_StyledBackground)
        row = W.QHBoxLayout(self)
        row.setContentsMargins(8, 2, 2, 2)
        row.setSpacing(2)
        self.title = W.QLabel(name)
        self.title.setProperty("role", "panelTitle")
        self.switcher = W.QToolButton(text="▾", toolTip="Switch panel", popupMode=W.QToolButton.InstantPopup)
        self.switcher.setObjectName("panelSwitcher")
        menu = W.QMenu(self.switcher)
        menu.aboutToShow.connect(lambda: fill_menu(menu))
        self.switcher.setMenu(menu)
        self.close_button = W.QToolButton(icon=tool_icon("close"), toolTip="Close panel")
        self.close_button.setIconSize(QtCore.QSize(ICON_PX, ICON_PX))
        self.close_button.clicked.connect(lambda _=False: close())
        row.addWidget(self.title)
        row.addWidget(self.switcher)
        row.addStretch(1)
        row.addWidget(self.close_button)


class PanelDocks(QtCore.QObject):
    """Every panel, its dock, and the access bars. The left and right bars are tool bars at the window edges. The
    bottom bar is not in the tool bar area: the status bar row holds it (see StatusBarMixin), so that it spends no row
    of its own. Nobody can hide a bar, so no panel is out of reach."""

    def __init__(self, main: W.QMainWindow):
        super().__init__(main)
        self.main = main
        self.panels: dict[str, Panel] = {}       # in the order they were added: the order of the icons in a bar
        self.bars: dict[Qt.DockWidgetArea, W.QToolBar] = {}
        for side, toolbar_area, label in ((Qt.LeftDockWidgetArea, Qt.LeftToolBarArea, "Left"),
                                          (Qt.RightDockWidgetArea, Qt.RightToolBarArea, "Right"),
                                          (Qt.BottomDockWidgetArea, None, "Bottom")):
            bar = W.QToolBar(f"{label} access bar")
            bar.setObjectName(f"{label} access bar")
            bar.setProperty("panelBar", True)
            bar.setMovable(False)
            bar.setFloatable(False)
            bar.setIconSize(QtCore.QSize(ICON_PX, ICON_PX))
            if toolbar_area is not None:
                main.addToolBar(toolbar_area, bar)
            self.bars[side] = bar
        self._open_before_suspend: set[str] | None = None

    def add(self, widget: W.QWidget, name: str, icon: str, side: Qt.DockWidgetArea,
            on_shown: Callable[[], None] | None = None):
        """Dock a panel on `side`. The first panel added to a side is the one open there."""
        dock = W.QDockWidget(name, self.main)
        dock.setObjectName(name)            # the saved window layout finds the dock by this name
        dock.setWidget(widget)
        dock.setFeatures(W.QDockWidget.DockWidgetClosable | W.QDockWidget.DockWidgetMovable)
        dock.setAllowedAreas(SIDES)         # a dock at the top would have nowhere to put its icon
        dock.setTitleBarWidget(PanelHeader(name, dock.close, lambda menu: self._fill_menu(menu, name)))
        bar_action = W.QAction(tool_icon(icon), name, self, checkable=True, toolTip=name)
        bar_action.triggered.connect(lambda _=False: self.toggle(name))
        panel = self.panels[name] = Panel(name, dock, bar_action, side, on_shown)
        self.main.addDockWidget(side, dock)
        if self._open_beside(panel):
            dock.hide()
        panel.was_shown = not dock.isHidden()       # open from the start is not "became shown": building calls no hook
        dock.visibilityChanged.connect(self._sync)
        dock.dockLocationChanged.connect(lambda area: self._moved(panel, area))
        self._rehome()

    def dock(self, name: str) -> W.QDockWidget:
        return self.panels[name].dock

    def shown(self, name: str) -> bool:
        """The user's choice (isHidden), not isVisible: a window that is not on screen still counts as shown."""
        return not self.panels[name].dock.isHidden()

    def show(self, name: str) -> bool:
        """Open panel `name`, in place of the panel docked on its side. False when there is no such panel."""
        panel = self.panels.get(name)
        if panel is None:
            return False
        self._close_beside(panel)
        panel.dock.show()
        panel.dock.raise_()                 # the front tab, when a drop put it in a tab group
        self._sync()
        return True

    def toggle(self, name: str):
        """The access bar's click: open the panel, or close it when it is already open."""
        if self.shown(name):
            self.panels[name].dock.hide()
            self._sync()                    # visibilityChanged does not come while the window is off screen
        else:
            self.show(name)

    def settle(self):
        """Take each panel's side from where a restored layout put it. restoreState reports a docked panel's move as a
        drop, but not a floating one's."""
        for panel in self.panels.values():
            self._moved(panel, self.main.dockWidgetArea(panel.dock))

    def suspend(self):
        """Hide the panels and the bars for the start page, and remember which panels were open."""
        if self._open_before_suspend is None:
            self._open_before_suspend = {name for name in self.panels if self.shown(name)}
            for panel in self.panels.values():
                panel.dock.hide()
            self._show_bars()

    def resume(self):
        """Bring the panels and the bars back as they were before `suspend`."""
        if self._open_before_suspend is not None:
            open_before, self._open_before_suspend = self._open_before_suspend, None
            for name, panel in self.panels.items():
                panel.dock.setVisible(name in open_before)
            self._show_bars()

    def _open_beside(self, panel: Panel) -> list[Panel]:
        area = self.main.dockWidgetArea(panel.dock)
        return [p for p in self.panels.values() if p is not panel and not p.dock.isHidden()
                and not p.dock.isFloating() and self.main.dockWidgetArea(p.dock) == area]

    def _close_beside(self, panel: Panel):
        if not panel.dock.isFloating():
            for other in self._open_beside(panel):
                other.dock.hide()

    def _moved(self, panel: Panel, area: Qt.DockWidgetArea):
        """A drop, or a restored layout: the panel's icon goes to the bar of its side, and an open panel is the one
        open there."""
        if area in self.bars:
            panel.side = area
        if not panel.dock.isHidden():
            self._close_beside(panel)
        self._rehome()

    def _fill_menu(self, menu: W.QMenu, name: str):
        menu.clear()
        for p in self.panels.values():
            if p.side == self.panels[name].side:
                action = menu.addAction(p.bar_action.icon(), p.name)
                action.setCheckable(True)
                action.setChecked(self.shown(p.name))
                action.triggered.connect(lambda _=False, n=p.name: self.show(n))

    def _rehome(self):
        """Put each panel's icon in the bar of its side. A bar whose icons did not change keeps its buttons."""
        for side, bar in self.bars.items():
            icons = [p.bar_action for p in self.panels.values() if p.side == side]
            if bar.actions() != icons:
                for action in bar.actions():
                    bar.removeAction(action)
                bar.addActions(icons)
        self._show_bars()
        self._sync()

    def _show_bars(self):
        on = self._open_before_suspend is None
        for bar in self.bars.values():
            bar.setVisible(on and bool(bar.actions()))

    def _sync(self, *_):
        became_shown = []
        for name, p in self.panels.items():
            shown = self.shown(name)
            p.bar_action.setChecked(shown)
            if shown and not p.was_shown and p.on_shown:
                became_shown.append(p.on_shown)
            p.was_shown = shown
        for hook in became_shown:
            hook()
