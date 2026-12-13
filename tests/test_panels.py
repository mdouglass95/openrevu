"""The side and bottom panels (openrevu/gui/panels/). Fixtures `app`, `win`, `default_theme_after`: tests/conftest.py."""
from pathlib import Path

import fitz
import pytest

pytest.importorskip("PyQt5")

from PyQt5 import QtCore, QtTest, QtWidgets as W

from openrevu import theme
from openrevu.gui import Main
from openrevu.gui.prefs import Prefs

DATA = Path(__file__).parent / "data" / "panels"

# panel name -> the dock attribute of the window that holds it
PANELS = {**dict.fromkeys(("Thumbnails", "Bookmarks", "Search", "Layers", "Sheets"), "left_dock"),
          **dict.fromkeys(("Properties", "Tool Chest", "Measurements"), "right_dock"),
          "Markups List": "d_markups"}


def ink(icon, px=22):
    img = icon.pixmap(px, px).toImage()
    return {img.pixelColor(x, y).name() for x in range(img.width()) for y in range(img.height())
            if img.pixelColor(x, y).alpha() == 255}


def access_button(win, name) -> W.QToolButton:
    """The panel access bar's button for a panel, found the way a user finds it: by its tooltip, on a tool bar."""
    found = [b for b in win.findChildren(W.QToolButton) if b.toolTip() == name and isinstance(b.parent(), W.QToolBar)]
    assert len(found) == 1, f"{len(found)} access bar buttons for {name!r}"
    return found[0]


def header_of(dock) -> W.QWidget:
    assert dock.titleBarWidget() is not None, f"{dock.windowTitle()!r} still has the default dock title bar"
    return dock.titleBarWidget()


def header_title(dock) -> str:
    return header_of(dock).findChild(W.QLabel).text()


def header_button(dock, tip) -> W.QToolButton:
    return next(b for b in header_of(dock).findChildren(W.QToolButton) if b.toolTip() == tip)


def click(button):
    QtTest.QTest.mouseClick(button, QtCore.Qt.LeftButton)


def test_panel_icons_follow_a_theme_switch(win, app, default_theme_after):
    theme.apply(app, "light")
    app.processEvents()
    assert ink(access_button(win, "Thumbnails").icon()) == {theme.LIGHT.text}


@pytest.mark.parametrize("name", PANELS)
def test_access_bar_button_opens_its_panel_and_the_header_names_it(win, app, name):
    dock = getattr(win, PANELS[name])
    dock.hide(); app.processEvents()
    click(access_button(win, name)); app.processEvents()
    assert not dock.isHidden() and header_title(dock) == name
    assert access_button(win, name).isChecked()


def test_clicking_the_open_panels_button_collapses_it_and_the_bar_stays(win, app):
    win.show_panel("Layers"); app.processEvents()
    button = access_button(win, "Layers")
    assert button.isChecked() and not win.left_dock.isHidden()
    click(button); app.processEvents()
    assert win.left_dock.isHidden() and not button.isChecked() and button.isVisible()
    click(button); app.processEvents()
    assert not win.left_dock.isHidden() and button.isChecked() and header_title(win.left_dock) == "Layers"


def test_only_the_open_panels_button_is_highlighted(win, app):
    win.show_panel("Search"); app.processEvents()
    lit = [n for n in PANELS if PANELS[n] == "left_dock" and access_button(win, n).isChecked()]
    assert lit == ["Search"]


def test_header_menu_switches_panels_and_the_close_button_closes_the_dock(win, app):
    dock = win.right_dock
    menu = header_of(dock).findChild(W.QToolButton, "panelSwitcher").menu()
    names = [a.text() for a in menu.actions() if a.text()]
    assert names == ["Properties", "Tool Chest", "Measurements"]
    next(a for a in menu.actions() if a.text() == "Tool Chest").trigger(); app.processEvents()
    assert header_title(dock) == "Tool Chest" and access_button(win, "Tool Chest").isChecked()
    click(header_button(dock, "Close panel")); app.processEvents()
    assert dock.isHidden() and access_button(win, "Tool Chest").isVisible()


def test_the_start_page_hides_the_panels_and_their_bars_and_a_document_brings_them_back(win, app):
    path = win.doc.path
    win.close_tab(0); app.processEvents()
    assert win.left_dock.isHidden() and not access_button(win, "Thumbnails").isVisible()
    win.open(path); app.processEvents()
    assert not win.left_dock.isHidden() and access_button(win, "Thumbnails").isVisible()


def _two_markups(win):
    win.doc.add_rect(0, fitz.Rect(100, 100, 160, 160)); win.doc.markups()[0].set_subject("Plumbing riser")
    win.doc.add_rect(0, fitz.Rect(100, 200, 160, 260)); win.doc.markups()[1].set_subject("Electrical panel")
    win._after_change()


def _clear_button(field):
    """The field's trailing action: the clear button."""
    return next(a for a in field.actions() if a.toolTip() == "Clear the search")


def test_search_field_filters_the_markups_list_and_clear_resets_it(win, app):
    _two_markups(win)
    assert win.mk_table.rowCount() == 2
    QtTest.QTest.keyClicks(win.mk_filter, "plumb")
    QtTest.QTest.keyClick(win.mk_filter, QtCore.Qt.Key_Return)
    assert win.mk_table.rowCount() == 1 and win.mk_table.item(0, 1).text() == "Plumbing riser"
    assert _clear_button(win.mk_filter).isVisible()
    _clear_button(win.mk_filter).trigger()
    QtTest.QTest.keyClick(win.mk_filter, QtCore.Qt.Key_Return)
    assert win.mk_filter.text() == "" and win.mk_table.rowCount() == 2
    assert not _clear_button(win.mk_filter).isVisible()


def test_markups_list_rows_are_compact(win):
    _two_markups(win)
    assert win.mk_table.rowHeight(0) <= theme.ROW_PX


def test_properties_panel_shows_a_muted_empty_state_then_collapsible_sections(win, app):
    win.show_panel("Properties"); win.cv.select(None); app.processEvents()
    assert win.p_empty.isVisible() and not win.p_sections.isVisible()
    _two_markups(win)
    win.cv.select(win.doc.markups()[0]); app.processEvents()
    assert not win.p_empty.isVisible() and win.p_sections.isVisible()
    headers = {b.text()[3:]: b for b in win.p_sections.findChildren(W.QPushButton, "sectionHeader")}
    assert set(headers) == {"General", "Appearance"}
    assert win.p_subject.isVisible() and win.p_subject.text() == "Plumbing riser"
    click(headers["General"]); app.processEvents()
    assert not win.p_subject.isVisible() and headers["General"].text().startswith("▸")
    click(headers["General"]); app.processEvents()
    assert win.p_subject.isVisible()


def _prefs_from(state: str) -> Prefs:
    """Preferences as an older version saved them: the window state and geometry (both are needed to restore)."""
    prefs = Prefs()
    prefs.set("state", QtCore.QByteArray((DATA / f"state_{state}.bin").read_bytes()))
    prefs.set("geometry", QtCore.QByteArray((DATA / "geometry.bin").read_bytes()))
    return prefs


@pytest.mark.parametrize("state", ["default", "rearranged", "start_page"])
def test_a_layout_saved_before_the_access_bars_restores(app, tmp_path, state):
    """tests/data/panels/*.bin were written by the code before the access bars (tests/data/panels/make_state.py)."""
    w = Main(prefs=_prefs_from(state)); w.show(); app.processEvents()
    d = fitz.open(); d.new_page().insert_text((72, 100), "x"); p = tmp_path / "a.pdf"; d.save(p)
    w.open(str(p)); app.processEvents()
    for name in PANELS:                                      # every panel is reachable from its bar
        assert access_button(w, name).isVisible()
    area = {n: w.dockWidgetArea(getattr(w, a)) for n, a in PANELS.items()}
    if state == "default":
        assert all(not getattr(w, a).isHidden() for a in set(PANELS.values()))
        assert area["Thumbnails"] == QtCore.Qt.LeftDockWidgetArea and area["Markups List"] == QtCore.Qt.BottomDockWidgetArea
    if state == "rearranged":
        assert w.left_dock.isHidden() and area["Markups List"] == QtCore.Qt.RightDockWidgetArea
    for n in ("Thumbnails", "Properties", "Markups List"):   # whatever was restored, a click on the bar brings the panel up
        getattr(w, PANELS[n]).hide(); app.processEvents()
        click(access_button(w, n)); app.processEvents()
        assert not getattr(w, PANELS[n]).isHidden() and header_title(getattr(w, PANELS[n])) == n
    bar = access_button(w, "Thumbnails").parent()
    assert w.toolBarArea(bar) == QtCore.Qt.LeftToolBarArea


def test_closing_the_window_saves_the_layout_the_user_had_not_the_start_page_one(app, tmp_path):
    prefs = Prefs()
    d = fitz.open(); d.new_page().insert_text((72, 100), "x"); p = tmp_path / "a.pdf"; d.save(p)
    w = Main(str(p), prefs=prefs); w.show(); app.processEvents()
    w.close(); app.processEvents()                           # closing the tab hid the panels before the layout was saved
    w2 = Main(prefs=prefs); w2.show(); app.processEvents()
    w2.open(str(p)); app.processEvents()
    assert [not x.isHidden() for x in (w2.left_dock, w2.right_dock, w2.d_markups)] == [True, True, True]
