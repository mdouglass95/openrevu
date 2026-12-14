"""The side and bottom panels (openrevu/gui/panels/). Fixtures `app`, `win`, `default_theme_after`: tests/conftest.py."""
from pathlib import Path

import fitz
import pytest

pytest.importorskip("PyQt5")

from PyQt5 import QtCore, QtGui, QtTest, QtWidgets as W

from openrevu import theme
from openrevu.core import Document
from openrevu.gui import Main
from openrevu.gui.panels.area import AccessBars, PanelArea
from openrevu.gui.panels.widgets import ElidedLabel, Section
from openrevu.gui.prefs import Prefs

DATA = Path(__file__).parent / "data" / "panels"
Qt = QtCore.Qt

# panel name -> the attribute of the window that holds its area
PANELS = {**dict.fromkeys(("Thumbnails", "Bookmarks", "Search", "Layers", "Sheets"), "left_panels"),
          **dict.fromkeys(("Properties", "Tool Chest", "Measurements"), "right_panels"),
          "Markups List": "bottom_panels"}


@pytest.fixture
def pdf(tmp_path):
    """The path of a one-page PDF."""
    d = fitz.open()
    d.new_page().insert_text((72, 100), "x")
    p = tmp_path / "a.pdf"
    d.save(p)
    return str(p)


def ink(icon, px=22):
    img = icon.pixmap(px, px).toImage()
    return {img.pixelColor(x, y).name() for x in range(img.width()) for y in range(img.height())
            if img.pixelColor(x, y).alpha() == 255}


def dock_of(win, name) -> W.QDockWidget:
    return getattr(win, PANELS[name]).dock


def access_button(win, name) -> W.QToolButton:
    """The panel access bar's button for a panel, found the way a user finds it: by its tooltip, on a tool bar."""
    found = [b for b in win.findChildren(W.QToolButton) if b.toolTip() == name and isinstance(b.parent(), W.QToolBar)]
    assert len(found) == 1, f"{len(found)} access bar buttons for {name!r}"
    return found[0]


def bar_side(win, name) -> str:
    """Where a panel's button is on screen: at the left or right edge, or in the status bar row (bottom)."""
    bar = access_button(win, name).parent()
    side = {Qt.LeftToolBarArea: "left", Qt.RightToolBarArea: "right"}.get(win.toolBarArea(bar))
    return side or ("bottom" if win.statusBar().isAncestorOf(bar) else "nowhere")


def open_on(win, area) -> list[str]:
    """The names of the docked panels open on one side of the window, tabbed ones included."""
    return [header_title(d) for d in win.findChildren(W.QDockWidget)
            if win.dockWidgetArea(d) == area and not d.isFloating() and not d.isHidden()]


def lit_on(win, side) -> list[str]:
    """The highlighted icons in one side's access bar."""
    return [n for n in PANELS if bar_side(win, n) == side and access_button(win, n).isChecked()]


DEFAULT_SIDES = {**dict.fromkeys(("Thumbnails", "Bookmarks", "Search", "Layers", "Sheets"), "left"),
                 **dict.fromkeys(("Properties", "Tool Chest", "Measurements"), "right"), "Markups List": "bottom"}


def header_of(dock) -> W.QWidget:
    assert dock.titleBarWidget() is not None, f"{dock.windowTitle()!r} still has the default dock title bar"
    return dock.titleBarWidget()


def header_title(dock) -> str:
    return header_of(dock).findChild(W.QLabel).text()


def header_button(dock, tip) -> W.QToolButton:
    return next(b for b in header_of(dock).findChildren(W.QToolButton) if b.toolTip() == tip)


def click(button):
    QtTest.QTest.mouseClick(button, Qt.LeftButton)


def visible_text(win) -> list[str]:
    return [lbl.text() for lbl in win.findChildren(W.QLabel) if lbl.isVisible()]


def sections(win) -> dict[str, Section]:
    return {s.title: s for s in win.findChildren(Section)}


def appearance_rows(win) -> dict[str, str]:
    """The Appearance section as the user reads it: row label -> value text."""
    form = sections(win)["Appearance"].body.layout()
    rows = {}
    for r in range(form.rowCount()):
        label, value = (form.itemAt(r, role).widget() for role in (W.QFormLayout.LabelRole, W.QFormLayout.FieldRole))
        doc = QtGui.QTextDocument()
        doc.setHtml(value.text())
        rows[label.text()] = doc.toPlainText()
    return rows


def test_panel_icons_follow_a_theme_switch(win, app, default_theme_after):
    theme.apply(app, "light")
    app.processEvents()
    assert ink(access_button(win, "Thumbnails").icon()) == {theme.LIGHT.text}


@pytest.mark.parametrize("name", PANELS)
def test_access_bar_button_opens_its_panel_and_the_header_names_it(win, app, name):
    dock = dock_of(win, name)
    dock.hide(); app.processEvents()
    click(access_button(win, name)); app.processEvents()
    assert not dock.isHidden() and header_title(dock) == name
    assert access_button(win, name).isChecked()


def test_clicking_the_open_panels_button_collapses_it_and_the_bar_stays(win, app):
    win.show_panel("Layers"); app.processEvents()
    button, dock = access_button(win, "Layers"), dock_of(win, "Layers")
    assert button.isChecked() and not dock.isHidden()
    click(button); app.processEvents()
    assert dock.isHidden() and not button.isChecked() and button.isVisible()
    click(button); app.processEvents()
    assert not dock.isHidden() and button.isChecked() and header_title(dock) == "Layers"


def test_only_the_open_panels_button_is_highlighted(win, app):
    win.show_panel("Search"); app.processEvents()
    lit = [n for n in PANELS if PANELS[n] == "left_panels" and access_button(win, n).isChecked()]
    assert lit == ["Search"]


def test_header_menu_switches_panels_and_the_close_button_closes_the_dock(win, app):
    dock = dock_of(win, "Properties")
    menu = header_of(dock).findChild(W.QToolButton, "panelSwitcher").menu()
    names = [a.text() for a in menu.actions() if a.text()]
    assert names == ["Properties", "Tool Chest", "Measurements"]
    next(a for a in menu.actions() if a.text() == "Tool Chest").trigger(); app.processEvents()
    assert header_title(dock) == "Tool Chest" and access_button(win, "Tool Chest").isChecked()
    click(header_button(dock, "Close panel")); app.processEvents()
    assert dock.isHidden() and access_button(win, "Tool Chest").isVisible()


def test_show_panel_with_an_unknown_name_changes_nothing(win, app):
    assert win.show_panel("Layers") is True
    assert win.show_panel("No such panel") is False
    assert header_title(dock_of(win, "Layers")) == "Layers"


# ---------- access bars follow the docks ----------

def test_each_panels_icon_is_in_the_bar_of_the_dock_area_it_sits_in(win):
    assert {n: bar_side(win, n) for n in PANELS} == {
        **dict.fromkeys(("Thumbnails", "Bookmarks", "Search", "Layers", "Sheets"), "left"),
        **dict.fromkeys(("Properties", "Tool Chest", "Measurements"), "right"), "Markups List": "bottom"}


def test_the_bottom_icons_sit_at_the_left_end_of_the_status_bar_row(win, app):
    sb, button = win.statusBar(), access_button(win, "Markups List")
    assert sb.isAncestorOf(button) and button.isVisible() and button.mapTo(sb, QtCore.QPoint(0, 0)).x() < 40
    assert sb.height() <= 32                                  # the icon spends no row of its own
    win.statusBar().showMessage("A message"); app.processEvents()
    assert button.isVisible()                                 # a message does not hide the icons
    assert "A message" in visible_text(sb)


def test_moving_a_dock_moves_its_icons_to_that_side(win, app):
    win.addDockWidget(Qt.RightDockWidgetArea, win.bottom_panels.dock); app.processEvents()
    assert bar_side(win, "Markups List") == "right"
    assert not [b for b in win.statusBar().findChildren(W.QToolButton) if b.isVisible()]    # nothing left in the status bar
    win.addDockWidget(Qt.BottomDockWidgetArea, win.left_panels.dock); app.processEvents()
    assert bar_side(win, "Sheets") == "bottom" and bar_side(win, "Thumbnails") == "bottom"
    assert win.toolBarArea(access_button(win, "Properties").parent()) == Qt.RightToolBarArea


def test_dragging_a_panel_to_another_side_moves_only_that_panel(win, app):
    win.addDockWidget(Qt.LeftDockWidgetArea, dock_of(win, "Properties")); app.processEvents()     # what a drop does
    assert bar_side(win, "Properties") == "left"
    assert bar_side(win, "Tool Chest") == "right" and bar_side(win, "Measurements") == "right"


def _drop_on_the_left_by_tabbing(win):
    win.tabifyDockWidget(dock_of(win, "Thumbnails"), dock_of(win, "Properties"))


def _drop_on_the_left_by_splitting(win):
    win.addDockWidget(Qt.LeftDockWidgetArea, dock_of(win, "Properties"), Qt.Vertical)


@pytest.mark.parametrize("drop", [_drop_on_the_left_by_tabbing, _drop_on_the_left_by_splitting])
def test_a_panel_dropped_on_another_side_is_the_one_panel_open_there(win, app, drop):
    assert open_on(win, Qt.LeftDockWidgetArea) == ["Thumbnails"]
    drop(win); app.processEvents()
    assert open_on(win, Qt.LeftDockWidgetArea) == ["Properties"]
    assert lit_on(win, "left") == ["Properties"] and len(lit_on(win, "right")) <= 1
    for name in [n for n in PANELS if bar_side(win, n) == "left"]:
        if not access_button(win, name).isChecked():
            click(access_button(win, name)); app.processEvents()
        assert open_on(win, Qt.LeftDockWidgetArea) == [name] and lit_on(win, "left") == [name]


def test_a_floating_dock_keeps_its_icons_where_they_were(win, app):
    dock = win.right_panels.dock
    dock.setFloating(True); app.processEvents()
    assert bar_side(win, "Properties") == "right" and access_button(win, "Properties").isVisible()
    dock.setFloating(False); app.processEvents()
    assert bar_side(win, "Properties") == "right"


def test_a_dock_cannot_be_dropped_at_the_top_where_there_is_no_access_bar(win):
    for area in win.panel_areas:
        assert not area.dock.isAreaAllowed(Qt.TopDockWidgetArea)
        assert all(area.dock.isAreaAllowed(a) for a in (Qt.LeftDockWidgetArea, Qt.RightDockWidgetArea,
                                                        Qt.BottomDockWidgetArea))


def test_a_dock_put_at_the_top_keeps_its_icons_in_its_last_bar(win, app):
    """Qt still puts a dock at the top when told to, as a layout saved by an older version can."""
    win.addDockWidget(Qt.TopDockWidgetArea, win.right_panels.dock); app.processEvents()
    assert win.dockWidgetArea(win.right_panels.dock) == Qt.TopDockWidgetArea
    assert bar_side(win, "Properties") == "right" and access_button(win, "Properties").isVisible()
    click(access_button(win, "Properties")); app.processEvents()
    assert win.right_panels.dock.isHidden()


def test_the_access_bars_cannot_be_hidden_from_the_right_click_menu(win):
    texts = [a.text() for a in win.createPopupMenu().actions()]
    assert "Properties" in texts and "Markups List" in texts       # the main tool bar and a dock are still listed
    assert not [t for t in texts if "access bar" in t]


# ---------- start page ----------

def test_the_start_page_hides_the_panels_and_their_bars_and_a_document_brings_them_back(win, app):
    path = win.doc.path
    win.close_tab(0); app.processEvents()
    assert win.left_panels.dock.isHidden() and not access_button(win, "Thumbnails").isVisible()
    assert not access_button(win, "Markups List").isVisible()
    win.open(path); app.processEvents()
    assert not win.left_panels.dock.isHidden() and access_button(win, "Thumbnails").isVisible()
    assert access_button(win, "Markups List").isVisible()


def test_a_dock_the_user_had_closed_stays_closed_after_the_start_page(win, app):
    path = win.doc.path
    win.right_panels.dock.hide(); app.processEvents()
    win.close_tab(0); app.processEvents()
    win.open(path); app.processEvents()
    assert [not a.dock.isHidden() for a in win.panel_areas] == [True, False, True]


# ---------- opening and refreshing ----------

def _count_sheet_reads(monkeypatch):
    calls = []
    real = Document.sheet_table
    monkeypatch.setattr(Document, "sheet_table", lambda self, *a, **k: calls.append(1) or real(self, *a, **k))
    return calls


def test_opening_the_sheets_panel_reads_the_pages_once(win, app, monkeypatch):
    calls = _count_sheet_reads(monkeypatch)
    click(access_button(win, "Sheets")); app.processEvents()
    assert calls == [1]
    assert win.sheets_table.rowCount() == 3


def test_hiding_and_showing_the_window_does_not_read_the_sheets_again(win, app, monkeypatch):
    win.show_panel("Sheets"); app.processEvents()
    calls = _count_sheet_reads(monkeypatch)
    win.hide(); app.processEvents(); win.show(); app.processEvents()      # what minimising and restoring does to the docks
    assert calls == []
    assert win.left_panels.shown("Sheets")


def test_the_on_shown_hook_runs_when_its_panel_becomes_shown_and_not_otherwise(app):
    main = W.QMainWindow()
    area = PanelArea(main, "Test", Qt.LeftDockWidgetArea, AccessBars(main))
    calls = []
    area.add(W.QLabel("a"), "A", "search")
    area.add(W.QLabel("b"), "B", "layers", on_shown=lambda: calls.append("B"))
    main.show(); app.processEvents()
    assert calls == []                                        # building the area and showing the window call nothing
    area.show("B")
    assert calls == ["B"]
    area.show("B"); area.show("B")
    assert calls == ["B"]                                     # already shown
    area.show("A"); area.show("B")
    assert calls == ["B", "B"]
    main.hide(); app.processEvents(); main.show(); app.processEvents()
    assert calls == ["B", "B"]                                # the window came back: the panel never went away
    area.toggle("B"); area.toggle("B")                        # collapse the dock, then open it again
    assert calls == ["B", "B", "B"]


def test_area_show_with_an_unknown_name_is_refused_without_an_error(app):
    main = W.QMainWindow()
    area = PanelArea(main, "Test", Qt.LeftDockWidgetArea, AccessBars(main))
    area.add(W.QLabel("a"), "A", "search")
    assert area.show("Nope") is False and area.current == "A"


def test_an_area_remembers_whether_its_dock_was_open_over_a_suspend(app):
    main = W.QMainWindow()
    bars = AccessBars(main)
    open_area, closed_area = (PanelArea(main, t, Qt.LeftDockWidgetArea, bars) for t in ("Open", "Closed"))
    for a in (open_area, closed_area):
        a.add(W.QLabel("a"), a.dock.windowTitle() + " panel", "search")
    closed_area.dock.hide()
    main.show(); app.processEvents()
    for a in (open_area, closed_area):
        a.suspend()
    assert open_area.dock.isHidden() and closed_area.dock.isHidden()
    for a in (open_area, closed_area):
        a.resume(); a.resume()                                # a second resume changes nothing
    assert not open_area.dock.isHidden() and closed_area.dock.isHidden()


# ---------- View menu ----------

def test_the_view_menu_has_an_entry_with_an_alt_number_for_every_panel(win, app):
    view = next(a.menu() for a in win.menuBar().actions() if a.text().replace("&", "") == "View")
    entries = {a.text(): a for a in view.actions() if a.text().endswith(" panel") and a.shortcut().toString().startswith("Alt+")}
    assert {t: a.shortcut().toString() for t, a in entries.items()} == {
        "Thumbnails panel": "Alt+1", "Bookmarks panel": "Alt+2", "Search panel": "Alt+3", "Layers panel": "Alt+4",
        "Properties panel": "Alt+5", "Tool Chest panel": "Alt+6", "Measurements panel": "Alt+7",
        "Sheets panel": "Alt+8", "Markups List panel": "Alt+9"}       # Sheets came last: the older numbers stay
    for name in PANELS:
        dock_of(win, name).hide(); app.processEvents()
        entries[f"{name} panel"].trigger(); app.processEvents()
        assert not dock_of(win, name).isHidden() and header_title(dock_of(win, name)) == name


# ---------- Markups List ----------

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
    QtTest.QTest.keyClick(win.mk_filter, Qt.Key_Return)
    assert win.mk_table.rowCount() == 1 and win.mk_table.item(0, 1).text() == "Plumbing riser"
    assert _clear_button(win.mk_filter).isVisible()
    _clear_button(win.mk_filter).trigger()
    QtTest.QTest.keyClick(win.mk_filter, Qt.Key_Return)
    assert win.mk_filter.text() == "" and win.mk_table.rowCount() == 2
    assert not _clear_button(win.mk_filter).isVisible()


def test_markups_list_rows_are_about_20_px(win):
    _two_markups(win)
    assert win.mk_table.rowHeight(0) <= 20


def test_elided_label_cuts_long_text_and_keeps_the_whole_text_as_its_tooltip(app):
    label = ElidedLabel()
    label.setText("Totals — " + "Length: 123.45 ft; " * 12)
    row = W.QWidget()
    W.QHBoxLayout(row).addWidget(label)
    row.resize(120, 20)
    assert label.shown_text().endswith("…") and len(label.shown_text()) < len(label.text())
    assert label.toolTip() == label.text()
    assert row.minimumSizeHint().width() < label.fontMetrics().horizontalAdvance(label.text())    # it never widens its row
    label.setText("short")
    assert label.shown_text() == "short"


# ---------- Properties panel ----------

def test_properties_panel_shows_a_muted_empty_state_then_collapsible_sections(win, app):
    win.show_panel("Properties"); win.cv.select(None); app.processEvents()
    assert "Select a markup to see its properties." in visible_text(win)
    assert not win.p_subject.isVisible()
    _two_markups(win)
    win.cv.select(win.doc.markups()[0]); app.processEvents()
    assert "Select a markup to see its properties." not in visible_text(win)
    assert set(sections(win)) == {"General", "Appearance"}
    assert win.p_subject.isVisible() and win.p_subject.text() == "Plumbing riser"
    general = sections(win)["General"]
    click(general.header); app.processEvents()
    assert not win.p_subject.isVisible() and general.header.text().startswith("▸")
    click(general.header); app.processEvents()
    assert win.p_subject.isVisible() and general.header.text().startswith("▾")


def test_appearance_shows_the_colours_width_and_opacity_of_the_selected_markup(win, app):
    win.doc.add_rect(0, fitz.Rect(100, 100, 160, 160), color=(1, 0, 0), width=2.5, fill=(0, 0, 1), opacity=0.5)
    win._after_change(); win.show_panel("Properties")
    win.cv.select(win.doc.markups()[0]); app.processEvents()
    assert appearance_rows(win) == {"Line colour": "■ #ff0000", "Fill colour": "■ #0000ff", "Width": "2.5", "Opacity": "0.50"}


def test_appearance_shows_none_for_a_missing_colour_and_one_for_a_zero_width(win, app):
    win.doc.add_rect(0, fitz.Rect(100, 100, 160, 160))        # no fill
    win.doc.markups()[0].set_width(0)
    win._after_change(); win.show_panel("Properties")
    win.cv.select(win.doc.markups()[0]); app.processEvents()
    rows = appearance_rows(win)
    assert rows["Fill colour"] == "None" and rows["Width"] == "1"


def test_appearance_shows_grey_and_cmyk_colours_as_the_rgb_they_draw_as(win, app):
    win.doc.add_rect(0, fitz.Rect(100, 100, 160, 160))
    win.doc.markups()[0].set_colors(stroke=[0.5], fill=[1, 0, 0, 0])      # grey, and cyan
    win._after_change(); win.show_panel("Properties")
    win.cv.select(win.doc.markups()[0]); app.processEvents()
    rows = appearance_rows(win)
    assert rows["Line colour"] == "■ #808080" and rows["Fill colour"] == "■ #00ffff"


# ---------- layouts saved by older versions ----------

def _prefs_from(state: str) -> Prefs:
    """Preferences as an older version saved them: the window state and geometry (both are needed to restore)."""
    prefs = Prefs()
    prefs.set("state", QtCore.QByteArray((DATA / f"state_{state}.bin").read_bytes()))
    prefs.set("geometry", QtCore.QByteArray((DATA / "geometry.bin").read_bytes()))
    return prefs


def _open_in_restored_window(app, pdf, state) -> Main:
    """tests/data/panels/*.bin were written by the code before the access bars (tests/data/panels/make_state.py)."""
    w = Main(prefs=_prefs_from(state)); w.show(); app.processEvents()
    w.open(pdf); app.processEvents()
    for name in PANELS:                                      # every panel is reachable from its bar
        assert access_button(w, name).isVisible()
    return w


def _a_click_on_the_bar_brings_each_panel_up(w, app):
    for n in ("Thumbnails", "Properties", "Markups List"):
        dock_of(w, n).hide(); app.processEvents()
        click(access_button(w, n)); app.processEvents()
        assert not dock_of(w, n).isHidden() and header_title(dock_of(w, n)) == n


@pytest.mark.parametrize("state", ["default", "rearranged", "start_page"])
def test_a_layout_saved_by_an_older_version_opens_at_the_default_layout(app, pdf, state):
    w = _open_in_restored_window(app, pdf, state)
    assert open_on(w, Qt.LeftDockWidgetArea) == ["Thumbnails"] and open_on(w, Qt.RightDockWidgetArea) == ["Properties"]
    assert open_on(w, Qt.BottomDockWidgetArea) == ["Markups List"]
    assert {n: bar_side(w, n) for n in PANELS} == DEFAULT_SIDES
    for name in PANELS:
        if not access_button(w, name).isChecked():
            click(access_button(w, name)); app.processEvents()
        assert not dock_of(w, name).isHidden() and header_title(dock_of(w, name)) == name


def test_the_default_layout_saved_before_the_access_bars_restores(app, pdf):
    w = _open_in_restored_window(app, pdf, "default")
    assert [not a.dock.isHidden() for a in w.panel_areas] == [True, True, True]
    assert w.dockWidgetArea(w.bottom_panels.dock) == Qt.BottomDockWidgetArea
    assert bar_side(w, "Thumbnails") == "left" and bar_side(w, "Markups List") == "bottom"
    _a_click_on_the_bar_brings_each_panel_up(w, app)


def test_a_rearranged_layout_saved_before_the_access_bars_keeps_each_icon_beside_its_dock(app, pdf):
    w = _open_in_restored_window(app, pdf, "rearranged")
    assert w.left_panels.dock.isHidden()
    assert w.dockWidgetArea(w.bottom_panels.dock) == Qt.RightDockWidgetArea
    assert bar_side(w, "Markups List") == "right" and bar_side(w, "Properties") == "right"
    assert bar_side(w, "Thumbnails") == "left"
    _a_click_on_the_bar_brings_each_panel_up(w, app)


def test_a_layout_saved_on_the_start_page_opens_with_the_panels_shown(app, pdf):
    """Before the access bars, closing the window on the start page saved every dock as hidden."""
    w = _open_in_restored_window(app, pdf, "start_page")
    assert [not a.dock.isHidden() for a in w.panel_areas] == [True, True, True]
    assert all(a.dock.isVisible() for a in w.panel_areas)
    _a_click_on_the_bar_brings_each_panel_up(w, app)


def test_closing_the_window_saves_the_layout_the_user_had_not_the_start_page_one(app, pdf):
    prefs = Prefs()
    w = Main(pdf, prefs=prefs); w.show(); app.processEvents()
    w.close(); app.processEvents()                           # closing the tab hid the panels before the layout was saved
    w2 = Main(prefs=prefs); w2.show(); app.processEvents()
    w2.open(pdf); app.processEvents()
    assert [not a.dock.isHidden() for a in w2.panel_areas] == [True, True, True]
