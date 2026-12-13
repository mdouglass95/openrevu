import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import fitz
import pytest

pytest.importorskip("PyQt5")
from PyQt5 import QtCore, QtGui, QtTest, QtWidgets

from openrevu import pdfa, theme
from openrevu.core import Document
from openrevu.gui import Main, parse_pages


def vp_pos(w, pno, x, y):
    """viewport position for a PDF point on page pno"""
    cv = w.cv
    sp = cv._to_scene(pno, (x, y))
    return cv.mapFromScene(sp)


def drag(w, pno, a, b):
    vp = w.cv.viewport()
    pa, pb = vp_pos(w, pno, *a), vp_pos(w, pno, *b)
    QtTest.QTest.mousePress(vp, QtCore.Qt.LeftButton, pos=pa)
    QtTest.QTest.mouseMove(vp, pb)
    QtTest.QTest.mouseRelease(vp, QtCore.Qt.LeftButton, pos=pb)


def click(w, pno, x, y, dbl=False):
    vp = w.cv.viewport()
    (QtTest.QTest.mouseDClick if dbl else QtTest.QTest.mouseClick)(vp, QtCore.Qt.LeftButton, pos=vp_pos(w, pno, x, y))


def test_parse_pages():
    assert parse_pages("1-3,5", 5) == [0, 1, 2, 4]
    assert parse_pages("2,2", 3) == [1]
    for bad in ("0", "4", "3-1", "", "a"):
        with pytest.raises(ValueError):
            parse_pages(bad, 3)


def test_draw_select_move_resize_delete_undo(win, app):
    w = win
    w.set_tool("Rectangle")
    drag(w, 0, (100, 150), (200, 220))
    assert len(w.doc.markups()) == 1 and w.mk_table.rowCount() == 1
    w.set_tool("Select")
    click(w, 0, 150, 180)
    m = w.cv.selected
    assert m is not None and m.kind == "Square"
    x0 = m.rect.x0
    drag(w, 0, (150, 180), (180, 200))
    assert w.cv.selected.rect.x0 == pytest.approx(x0 + 30, abs=1.5)
    r = w.cv.selected.rect
    # resize via bottom-right handle
    drag(w, 0, (r.x1 + 3, r.y1 + 3), (r.x1 + 43, r.y1 + 23))
    assert w.cv.selected.rect.width == pytest.approx(r.width + 40, abs=4)
    # properties edit
    w.p_subject.setText("Wall"); w.p_subject.editingFinished.emit()
    assert w.doc.markups()[0].subject == "Wall"
    w.p_status.setCurrentIndex(1); w.p_status.activated.emit(1)
    assert w.doc.markups()[0].status == "Accepted"
    w.p_reply.setText("noted"); w.p_reply.returnPressed.emit()
    assert w.p_replies.count() == 1
    # copy / paste
    w.copy_markup(); w.paste_markup()
    assert len(w.doc.markups()) == 2
    w.undo(); assert len(w.doc.markups()) == 1
    w.redo(); assert len(w.doc.markups()) == 2
    # delete via key
    w.cv.select(w.doc.markups()[0])
    QtTest.QTest.keyClick(w.cv, QtCore.Qt.Key_Delete)
    assert len(w.doc.markups()) == 1


def test_measure_on_second_page_with_continuous_layout(win):
    w = win
    w.doc.set_scale(Scale := __import__("openrevu.core", fromlist=["Scale"]).Scale("in", 1 / 72), page=1)
    w.set_tool("Length")
    w.cv.goto_page(1)
    click(w, 1, 100, 100); click(w, 1, 172, 100); click(w, 1, 172, 100, dbl=True)
    m = [x for x in w.doc.markups() if x.measurement()]
    assert len(m) == 1 and m[0].page_no == 1
    assert m[0].measurement()[1] == pytest.approx(1.0, rel=0.1)
    assert "Length" in w.totals.text()


def test_page_ops_via_ui(win, monkeypatch):
    w = win
    n = w.doc.page_count
    monkeypatch.setattr(QtWidgets.QInputDialog, "getInt", staticmethod(lambda *a, **k: (2, True)))
    w.insert_blank()
    assert w.doc.page_count == n + 1 and len(w.cv._rects) == n + 1
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(lambda *a, **k: ("2", True)))
    w.delete_pages()
    assert w.doc.page_count == n
    w.undo()
    assert w.doc.page_count == n + 1 and len(w.cv._rects) == n + 1


def test_search_bookmarks_navigation(win):
    w = win
    w.search_edit.setText("hello"); w.do_search()
    assert len(w._hits) == 3 and w.search_list.count() == 3
    w.next_hit()
    w.cv.goto_page(2)
    assert w.cv.current_page() == 2 and w.nav_bar.page_box.text() == "3 (3 of 3)"
    w.doc.add_bookmark("Third", 2); w.refresh_toc()
    assert w.toc.topLevelItemCount() == 1


def test_tabs_open_close_dedupe(win, tmp_path):
    w = win
    path = w.doc.path
    w.open(path)
    assert w.tabs.count() == 1
    d = fitz.open(); d.new_page(); p2 = str(tmp_path / "b.pdf"); d.save(p2)
    w.open(p2)
    assert w.tabs.count() == 2
    w.close_tab(1)
    assert w.tabs.count() == 1


def test_calibrate_and_text_tools_dialog_paths(win, monkeypatch):
    w = win
    monkeypatch.setattr(QtWidgets.QInputDialog, "getDouble", staticmethod(lambda *a, **k: (10.0, True)))
    monkeypatch.setattr(QtWidgets.QInputDialog, "getItem", staticmethod(lambda p, t, l, items, *a, **k: (items[0] if items[0] in ("This page", "All pages") else "m", True)))
    w.set_tool("Calibrate")
    drag(w, 0, (100, 300), (200, 300))
    assert w.doc.scale_for(0).unit == "m" and w.doc.scale_for(0).unit_per_pt == pytest.approx(0.1, rel=0.05)
    assert 1 not in w.doc.page_scales
    monkeypatch.setattr(QtWidgets.QInputDialog, "getMultiLineText", staticmethod(lambda *a, **k: ("hello box", True)))
    w.set_tool("Text")
    drag(w, 0, (100, 400), (250, 440))
    assert any(m.kind == "FreeText" for m in w.doc.markups())
    w.set_tool("Stamp")
    click(w, 0, 300, 500)
    assert any(m.subject == "Stamp" for m in w.doc.markups())


def test_unsaved_close_prompts(win, monkeypatch):
    w = win
    w.set_tool("Ellipse")
    drag(w, 0, (100, 100), (150, 150))
    assert w.doc.modified
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", staticmethod(lambda *a, **k: QtWidgets.QMessageBox.Cancel))
    w.close_tab(0)
    assert w.tabs.count() == 1
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", staticmethod(lambda *a, **k: QtWidgets.QMessageBox.Discard))
    w.close_tab(0)
    assert w.tabs.count() == 0


@pytest.mark.parametrize("rot", [90, 180, 270])
def test_draw_select_move_on_rotated_page(win, rot):
    w = win
    w.doc.doc[0].set_rotation(rot)
    w.cv.reload()
    w.set_tool("Rectangle")
    drag(w, 0, (100, 150), (200, 220))
    r0 = fitz.Rect(w.doc.markups()[0].rect)
    assert tuple(r0) == pytest.approx((99, 149, 201, 221), abs=3)  # lands where it was dragged
    w.set_tool("Select")
    click(w, 0, 150, 185)
    assert w.cv.selected is not None
    drag(w, 0, (150, 185), (180, 205))
    assert w.cv.selected.rect.x0 == pytest.approx(r0.x0 + 30, abs=2)
    assert w.cv.selected.rect.y0 == pytest.approx(r0.y0 + 20, abs=2)


def test_fill_tool_measures_clicked_room(app, tmp_path):
    pytest.importorskip("scipy")
    d = fitz.open(); p = d.new_page(width=600, height=800)
    p.draw_rect(fitz.Rect(100, 100, 400, 300), width=3)
    path = tmp_path / "room.pdf"; d.save(path)
    w = Main(str(path)); w.show(); app.processEvents()
    w.doc.set_scale(__import__("openrevu.core", fromlist=["Scale"]).Scale("m", 0.01))
    w.set_tool("Fill")
    click(w, 0, 250, 200)
    ms = [m for m in w.doc.markups() if m.measurement()]
    assert len(ms) == 1 and ms[0].subject == "Fill Area"
    assert ms[0].measurement()[1] * 10000 == pytest.approx(294 * 194, rel=0.03)
    w.set_tool("Fill")
    click(w, 0, 500, 600)  # outside: error reported, nothing added
    assert len([m for m in w.doc.markups() if m.measurement()]) == 1
    assert "enclosed" in w.statusBar().currentMessage()


def test_viewport_tool_and_sheet_actions(win, monkeypatch):
    w = win
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(lambda *a, **k: ("0.5:1:m", True)))
    w.set_tool("Viewport")
    drag(w, 0, (200, 200), (400, 400))
    assert len(w.doc.viewports) == 1 and w.doc.viewports[0][2].unit == "m"
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(lambda *a, **k: ("bogus", True)))
    w.set_tool("Viewport")  # single-use tools return to Select after each placement
    drag(w, 0, (100, 500), (150, 550))
    assert len(w.doc.viewports) == 1 and "Invalid" in w.statusBar().currentMessage()
    w.auto_bookmarks()
    assert "No sheet numbers" in w.statusBar().currentMessage() or "created" in w.statusBar().currentMessage()


# ---------- Revu-style workflow ----------
def test_single_use_tools_return_to_select_and_keep_tool_option(win):
    w = win
    w.set_tool("Rectangle")
    drag(w, 0, (100, 150), (200, 220))
    assert w.cv.tool == "Select" and w.tool_actions["Select"].isChecked()
    w.act_keep.setChecked(True)
    w.set_tool("Ellipse")
    drag(w, 0, (250, 150), (350, 220)); drag(w, 0, (250, 300), (350, 380))
    assert w.cv.tool == "Ellipse" and len([m for m in w.doc.markups() if m.kind == "Circle"]) == 2
    w.act_keep.setChecked(False)
    w.set_tool("Count")
    click(w, 0, 100, 400); click(w, 0, 150, 400)
    assert w.cv.tool == "Count" and w.doc.takeoff()[("count", "ea")] == 2


def test_toolbar_groups_remember_last_tool_and_show_options(win):
    w = win
    assert w.group_buttons["Shapes"].defaultAction() is w.tool_actions["Rectangle"]
    w.set_tool("Cloud")
    assert w.group_buttons["Shapes"].defaultAction() is w.tool_actions["Cloud"] and w.tool_actions["Cloud"].isChecked()
    assert w.cv.viewport().cursor().shape() == QtCore.Qt.CrossCursor
    w.set_tool("Pan"); assert w.cv.viewport().cursor().shape() == QtCore.Qt.OpenHandCursor
    w.set_tool("Select"); assert w.cv.viewport().cursor().shape() == QtCore.Qt.ArrowCursor
    assert not w.w_depth_visible() if hasattr(w, "w_depth_visible") else True
    w.set_tool("Volume"); assert all(a.isVisible() for a in w.opt_widgets["Volume"])
    assert not any(a.isVisible() for a in w.opt_widgets["Stamp"])
    w.set_tool("Stamp"); assert all(a.isVisible() for a in w.opt_widgets["Stamp"])


def test_properties_toolbar_edits_selection_or_defaults(win):
    w = win
    w._set_stroke((0.0, 0.0, 1.0))                 # nothing selected: sets the default for new markups
    assert w.color == (0.0, 0.0, 1.0) and w.cv.color == (0.0, 0.0, 1.0)
    w.set_tool("Rectangle"); drag(w, 0, (100, 150), (200, 220))
    m = w.doc.markups()[0]
    assert tuple(m.annot.colors["stroke"]) == (0.0, 0.0, 1.0)
    w.cv.select(m)                                  # selected: edits that markup only
    w._set_stroke((0.0, 1.0, 0.0)); w.w_width.setValue(5.0); w.w_opacity.setValue(0.5)
    m2 = w.doc.markups()[0]
    assert tuple(m2.annot.colors["stroke"]) == (0.0, 1.0, 0.0) and m2.annot.border["width"] == 5.0
    assert w.color == (0.0, 0.0, 1.0)               # default unchanged
    w.cv.select(None)
    assert w.w_width.value() == w.cv.width          # toolbar shows the defaults again
    w.set_tool("Rectangle"); w._set_fill((1.0, 1.0, 0.0)); drag(w, 0, (300, 150), (380, 220))
    filled = [x for x in w.doc.markups() if x.annot.colors.get("fill")]
    assert len(filled) == 1 and tuple(filled[0].annot.colors["fill"]) == (1.0, 1.0, 0.0)


def test_ten_clicks_on_the_width_spin_box_are_one_undo_step(win):
    w = win
    w.set_tool("Rectangle"); drag(w, 0, (100, 150), (200, 220))
    m = w.doc.markups()[0]; w.cv.select(m)
    before, steps = m.annot.border["width"], w.doc.undo_steps
    for _ in range(10):
        w.w_width.stepUp()
    assert w.doc.markups()[0].annot.border["width"] == before + 10 * w.w_width.singleStep()
    assert w.doc.undo_steps == steps + 1
    w.undo()
    assert w.doc.markups()[0].annot.border["width"] == before and w.doc.undo_steps == steps


def test_context_menu_actions(win, monkeypatch):
    w = win
    w.set_tool("Rectangle"); drag(w, 0, (100, 150), (200, 220))
    m = w.doc.markups()[0]; w.cv.select(m)
    menu = w.build_context_menu(m)
    labels = [a.text() for a in menu.actions() if not a.isSeparator()]
    assert labels == ["Properties", "Copy", "Duplicate", "Delete", "Set status", "Reply…", "Add to Tool Chest…"]
    status_menu = [a for a in menu.actions() if a.text() == "Set status"][0].menu()
    [a for a in status_menu.actions() if a.text() == "Rejected"][0].trigger()
    assert w.doc.markups()[0].status == "Rejected"
    [a for a in menu.actions() if a.text() == "Duplicate"][0].trigger()
    assert len(w.doc.markups()) == 2
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(lambda *a, **k: ("looks good", True)))
    [a for a in menu.actions() if a.text() == "Reply…"][0].trigger()
    assert [t for _, t in w.cv.selected.replies()] == ["looks good"]
    [a for a in menu.actions() if a.text() == "Delete"][0].trigger()
    assert len(w.doc.markups()) == 1
    empty = w.build_context_menu(None, 0, (50.0, 60.0))
    paste = empty.actions()[0]
    assert paste.text() == "Paste here" and paste.isEnabled()      # clipboard was filled by Duplicate
    paste.trigger()
    assert len(w.doc.markups()) == 2


def test_tool_chest_panel_activates_tools_stamps_and_saved(win, monkeypatch, tmp_path):
    w = win
    w.chest.path = str(tmp_path / "tc.json"); w.chest.items = {}
    top = {w.chest_tree.topLevelItem(i).text(0): w.chest_tree.topLevelItem(i) for i in range(w.chest_tree.topLevelItemCount())}
    assert set(top) == {"Shapes", "Text & Review", "Stamp & Sign", "Insert", "Measure", "Stamps", "My Tools"}
    cloud = [top["Shapes"].child(i) for i in range(top["Shapes"].childCount()) if top["Shapes"].child(i).text(0) == "Cloud"][0]
    w._chest_clicked(cloud); assert w.cv.tool == "Cloud"
    rejected = [top["Stamps"].child(i) for i in range(top["Stamps"].childCount()) if top["Stamps"].child(i).text(0) == "REJECTED"][0]
    w._chest_clicked(rejected); assert w.cv.tool == "Stamp" and w.cv.stamp_text == "REJECTED"
    click(w, 0, 300, 300)
    assert any(m.comment == "REJECTED" for m in w.doc.markups())
    # a stamp cannot be saved as a tool: the user gets a message, not a failing tool
    w.cv.select([m for m in w.doc.markups() if m.subject == "Stamp"][0])
    w.chest_add()
    assert "cannot be saved as a tool" in w.statusBar().currentMessage() and w.chest.items == {}
    w.copy_markup()
    assert "cannot be copied" in w.statusBar().currentMessage() and w.clipboard is None
    # a shape can
    w.set_tool("Rectangle"); drag(w, 0, (100, 150), (200, 220))
    w.cv.select([m for m in w.doc.markups() if m.kind == "Square"][0])
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(lambda *a, **k: ("My box", True)))
    w.chest_add()
    assert "My box" in w.chest.items
    mine = w.chest_my
    assert [mine.child(i).text(0) for i in range(mine.childCount())] == ["My box"]
    w._chest_clicked(mine.child(0))
    n = len(w.doc.markups()); click(w, 0, 150, 500)
    assert len(w.doc.markups()) == n + 1


def test_start_page_recent_files_and_panels(app, tmp_path):
    d = fitz.open(); d.new_page(); p = str(tmp_path / "r.pdf"); d.save(p)
    w = Main(); w.show(); app.processEvents()
    assert w.stack.currentWidget() is w.start and w.left_panels.dock.isHidden() and w.bottom_panels.dock.isHidden()
    assert w.start.recent.item(0).text() == "No recent files"
    w.open(p); app.processEvents()
    assert w.stack.currentWidget() is w.tabs and not w.left_panels.dock.isHidden() and not w.bottom_panels.dock.isHidden()
    assert w.prefs.recent() == [p]
    w.close_tab(0); app.processEvents()
    assert w.stack.currentWidget() is w.start and w.left_panels.dock.isHidden()
    assert "r.pdf" in w.start.recent.item(0).text()
    opened = []
    w.start.file_requested.connect(opened.append)
    w.start.recent.itemActivated.emit(w.start.recent.item(0))
    assert opened == [p]


def test_zooming_in_stops_at_the_zoom_box_maximum(win):
    w = win
    for _ in range(40):
        w.cv.set_zoom(w.cv.zoom * 1.25)
    assert w.nav_bar.zoom_box.currentText() == "800%"


def test_navigation_bar_status_bar_and_measurements_panel(win, tmp_path):
    w = win
    app = QtWidgets.QApplication.instance()
    w.cv.set_zoom(96 / 72 * 2)                      # 200%
    assert w.nav_bar.zoom_box.currentText() == "200%"
    assert w.nav_bar.page_box.text() == "1 (1 of 3)" and w.lbl_scale.text() == "Scale: not set"
    assert not hasattr(w, "lbl_page") and not hasattr(w, "lbl_zoom")
    w.nav_bar.zoom_box.setCurrentText("50%"); w.nav_bar.zoom_from_box()
    assert w.cv.zoom == pytest.approx(0.5 * 96 / 72) and w.nav_bar.zoom_box.currentText() == "50%"
    w.cv.fit_page()
    assert w.cv.zoom < 96 / 72 * 2
    w.cv.goto_page(2); assert w.nav_bar.page_box.text() == "3 (3 of 3)"
    # measurements panel
    w.show_panel("Measurements")
    w.doc.add_count(0, (5, 5), group="Door"); w.doc.add_count(0, (9, 9), group="Door"); w._after_change()
    rows = [[w.meas_table.item(r, c).text() for c in range(4)] for r in range(w.meas_table.rowCount())]
    assert rows == [["Door", "2", "2", "ea"]]
    assert "Page 3" in w.scale_lbl.text() and "Viewports on this page: 0" in w.scale_lbl.text()
    assert "Scale: not set" in w.scale_lbl.text() and "Default: not set" in w.scale_lbl.text()
    w.show_panel("Measurements"); app.processEvents()
    assert w.meas_table.isVisible() and not w.p_subject.isVisible()
    w.show_panel("Search"); app.processEvents()
    assert w.search_edit.isVisible() and not w.thumbs.isVisible()


def test_layers_panel_toggles_layers(app, tmp_path):
    d = fitz.open(); p = d.new_page(); d.add_ocg("Dims", on=True); d.add_ocg("Notes", on=False)
    path = str(tmp_path / "l.pdf"); d.save(path)
    w = Main(path); w.show(); app.processEvents()
    items = [w.layer_list.item(i) for i in range(w.layer_list.count())]
    assert [(i.text(), i.checkState() == QtCore.Qt.Checked) for i in items] == [("Dims", True), ("Notes", False)]
    items[1].setCheckState(QtCore.Qt.Checked)
    assert [l["on"] for l in w.doc.layers()] == [True, True]
    plain = fitz.open(); plain.new_page(); pp = str(tmp_path / "p.pdf"); plain.save(pp)
    w.open(pp)
    assert w.layer_list.item(0).text() == "This PDF has no layers."


def test_pan_tool_drags_the_view(win):
    w = win
    w.set_tool("Pan")
    w.cv.set_zoom(3.0); w.cv.verticalScrollBar().setValue(0)
    vp = w.cv.viewport()
    QtTest.QTest.mousePress(vp, QtCore.Qt.LeftButton, pos=QtCore.QPoint(300, 400))
    # a real drag holds the button down; QTest.mouseMove would send a move without it, which Qt ignores
    QtWidgets.QApplication.sendEvent(vp, QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(300, 300),
                                     QtCore.Qt.NoButton, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier))
    QtTest.QTest.mouseRelease(vp, QtCore.Qt.LeftButton, pos=QtCore.QPoint(300, 300))
    assert w.cv.verticalScrollBar().value() == 100
    assert w.doc.markups() == []
    assert w.cv.viewport().cursor().shape() == QtCore.Qt.OpenHandCursor


def test_markups_refresh_and_selection_measure_each_markup_once(win, monkeypatch):
    """Issue #40: the list, the per-subject table and the totals each called measurement() on every markup."""
    from openrevu.core import Markup
    w = win
    for y in (100, 150, 200):
        w.doc.add_length(0, [(10, y), (160, y)])
    w.doc.add_area(0, [(10, 300), (100, 300), (100, 400)])
    w.doc.add_rect(0, fitz.Rect(300, 300, 350, 350))
    calls = []
    real = Markup.measurement
    monkeypatch.setattr(Markup, "measurement", lambda self: calls.append(self.xref) or real(self))
    w.show_panel("Measurements")
    w.mk_status.setCurrentIndex(w.mk_status.count() - 1)   # a status filter hides every row, but not the totals
    calls.clear()
    w.refresh_markups()
    assert len(calls) == len(w.doc.markups()) == 5 and len(set(calls)) == 5
    assert w.mk_table.rowCount() == 0
    assert w.meas_table.rowCount() == 2 and "Length" in w.totals.text() and "Area" in w.totals.text()
    calls.clear()
    w.cv.selected = w.doc.markups()[0]; w._load_props()
    assert len(calls) == 1


def test_feet_inches_menu_toggle_redraws_labels_and_shows_in_the_list(win):
    from openrevu.core import Scale
    w = win
    w.doc.set_scale(Scale("ft", 1 / 12))
    w.doc.add_length(0, [(10, 100), (160.5, 100)]); w._after_change()
    assert "12.54 ft" in w.mk_table.item(0, 6).text()
    w.act_arch.setChecked(True); w.toggle_arch_units()
    assert w.doc.unit_style == "feet-inches" and "12' 6 1/2\"" in w.mk_table.item(0, 6).text()
    assert "12' 6 1/2\"" in w.totals.text()
    w.undo()
    assert w.doc.unit_style == "decimal" and not w.act_arch.isChecked()      # the menu follows the document


# ---------- custom columns and the Markup Summary ----------
def test_custom_columns_in_the_list_and_the_properties_panel(win, monkeypatch):
    w = win
    w.doc.add_rect(0, fitz.Rect(100, 200, 200, 260)); w._after_change()
    answers = iter([{"Name": "Cost", "Type (text, number, choice)": "number", "Choices (separate with commas)": ""},
                    {"Name": "Trade", "Type (text, number, choice)": "choice", "Choices (separate with commas)": "Electrical, Plumbing"}])
    monkeypatch.setattr(w, "_form_dialog", lambda *a, **k: next(answers))
    w.add_column_dialog(); w.add_column_dialog()
    headers = [w.mk_table.horizontalHeaderItem(i).text() for i in range(w.mk_table.columnCount())]
    assert headers[-2:] == ["Cost", "Trade"] and set(w.p_custom_editors) == {"Cost", "Trade"}
    assert not any(ed.isVisible() for _c, ed in w.p_custom_editors.values())      # nothing selected yet: the editors are hidden
    w.cv.select(w.doc.markups()[0])
    cost, trade = w.p_custom_editors["Cost"][1], w.p_custom_editors["Trade"][1]
    assert cost.isVisible() and trade.isVisible() and [trade.itemText(i) for i in range(trade.count())] == ["", "Electrical", "Plumbing"]
    cost.setText("1250.5"); cost.editingFinished.emit()
    trade.setCurrentText("Plumbing"); trade.activated.emit(2)
    assert w.doc.markups()[0].custom() == {"Cost": 1250.5, "Trade": "Plumbing"}
    row = [w.mk_table.item(0, c).text() for c in range(w.mk_table.columnCount())]
    assert row[-2:] == ["1250.5", "Plumbing"]
    w.mk_filter.setText("plumb"); w.mk_filter.returnPressed.emit(); assert w.mk_table.rowCount() == 1
    w.mk_filter.setText("nothing"); w.mk_filter.returnPressed.emit(); assert w.mk_table.rowCount() == 0
    w.mk_filter.setText(""); w.mk_filter.returnPressed.emit()
    cost.setText("abc"); cost.editingFinished.emit()                               # a bad number is refused with a message
    assert "needs a number" in w.statusBar().currentMessage() and w.doc.markups()[0].custom()["Cost"] == 1250.5
    assert cost.text() == "1250.5"                                                 # and the field shows the stored value again
    w.remove_column("Cost")
    assert [w.mk_table.horizontalHeaderItem(i).text() for i in range(w.mk_table.columnCount())][-1] == "Trade" and "Cost" not in w.p_custom_editors
    w.undo()
    assert "Cost" in w.p_custom_editors and w.doc.markups()[0].custom()["Cost"] == 1250.5


def test_header_menu_lists_add_and_remove(win):
    w = win
    w.doc.add_column("Cost", "number"); w._after_change()
    called = {}
    orig = QtWidgets.QMenu.exec_
    QtWidgets.QMenu.exec_ = lambda self, *a: called.update(actions=[x.text() for x in self.actions()]) or None
    try:
        w._header_menu(QtCore.QPoint(5, 5))
    finally:
        QtWidgets.QMenu.exec_ = orig
    assert called["actions"] == ["Add column…", "Remove column"]


def test_measurement_summary_names_area_and_volume_units(win, monkeypatch):
    d = win.doc
    d.add_area(0, [(10, 10), (110, 10), (110, 110), (10, 110)])
    d.add_area(0, [(10, 10), (110, 10), (110, 110), (10, 110)], subject="Volume", depth=2)
    d.add_length(0, [(10, 10), (110, 10)]); win._after_change()
    seen = {}

    def grab(dlg):
        t = dlg.findChild(QtWidgets.QTableWidget)
        seen.update(rows={t.item(r, 0).text(): t.item(r, 4).text() for r in range(t.rowCount())})
        return 0
    monkeypatch.setattr(QtWidgets.QDialog, "exec_", grab)
    win.show_summary()
    assert seen["rows"] == {"Area": "ft²", "Volume": "ft³", "Length": "ft"}


def test_export_markup_summary_from_the_menu(win, tmp_path, monkeypatch):
    w = win
    w.doc.add_rect(0, fitz.Rect(100, 200, 200, 260)); w.doc.markups()[0].set_comment("see this"); w._after_change()
    out = str(tmp_path / "sum.pdf")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (out, "")))
    monkeypatch.setattr(QtWidgets.QInputDialog, "getItem", staticmethod(lambda *a, **k: ("No", True)))
    w.export_summary_pdf()
    assert "Markup Summary saved: 1 markup" in w.statusBar().currentMessage()
    assert "see this" in fitz.open(out)[0].get_text() and fitz.open(out)[0].get_images() == []


# ---------- Image, Snapshot, Link tools ----------
def test_snapshot_copies_the_region_to_the_clipboard(win):
    w = win
    QtWidgets.QApplication.clipboard().clear()
    w.set_tool("Snapshot")
    drag(w, 0, (100, 100), (300, 250))
    img = QtWidgets.QApplication.clipboard().image()
    assert not img.isNull() and abs(img.width() - 2 * 200) <= 4 and abs(img.height() - 2 * 150) <= 4     # 2x of a 200 x 150 pt region
    assert "Snapshot copied" in w.statusBar().currentMessage() and w.doc.markups() == []                 # not stored in the PDF


def test_image_tool_places_a_picture_by_drag_or_click(win, tmp_path, monkeypatch):
    w = win
    png = str(tmp_path / "logo.png")
    pm = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 100, 50), False); pm.set_rect(pm.irect, (200, 30, 30)); pm.save(png)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (png, "")))
    w.set_tool("Image"); drag(w, 0, (100, 100), (300, 200))
    m = [x for x in w.doc.markups() if x.subject == "Image"]
    assert len(m) == 1 and m[0].kind == "Stamp" and m[0].rect.width <= 201
    w.set_tool("Image"); click(w, 0, 100, 400)                                  # a click keeps the picture's proportions
    r = [x for x in w.doc.markups() if x.subject == "Image"][-1].rect
    assert r.width == pytest.approx(100, abs=3) and r.height == pytest.approx(50, abs=3) and r.y0 == pytest.approx(400, abs=3)
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: ("", "")))
    n = len(w.doc.markups()); w.set_tool("Image"); drag(w, 0, (100, 500), (200, 560))
    assert len(w.doc.markups()) == n                                            # cancelled: nothing placed
    bad = tmp_path / "bad.png"; bad.write_bytes(b"not an image")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(bad), "")))
    w.set_tool("Image"); drag(w, 0, (100, 500), (200, 560))
    assert "Cannot use that image" in w.statusBar().currentMessage() and len(w.doc.markups()) == n


def test_link_tool_makes_page_and_web_links_and_refuses_bad_input(win, monkeypatch):
    w = win
    def link(text, region=((100, 100), (200, 140))):
        monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(lambda *a, **k: (text, True)))
        w.set_tool("Link"); drag(w, 0, *region)
    link("3"); link("www.example.org", ((100, 200), (200, 240))); link("https://a.b/c", ((100, 300), (200, 340)))
    links = w.doc.links(0)
    assert sorted((l["kind"], l.get("page", l.get("uri"))) for l in links) == sorted(
        [(fitz.LINK_GOTO, 2), (fitz.LINK_URI, "https://www.example.org"), (fitz.LINK_URI, "https://a.b/c")])
    for bad, msg in (("99", "There is no page 99"), ("0", "There is no page 0"), ("javascript:alert(1)", "needs a page number"), ("hello", "needs a page number")):
        n = len(w.doc.links(0)); link(bad, ((100, 400), (200, 440)))
        assert msg in w.statusBar().currentMessage() and len(w.doc.links(0)) == n
    n = len(w.doc.links(0))
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(lambda *a, **k: ("", False)))
    w.set_tool("Link"); drag(w, 0, (100, 500), (200, 540))
    assert len(w.doc.links(0)) == n                                              # cancelled


def test_unexpected_errors_show_a_dialog_instead_of_killing_the_app(app, monkeypatch):
    import sys
    from openrevu.gui import install_excepthook
    seen = {}
    monkeypatch.setattr(QtWidgets.QMessageBox, "exec_", lambda self: seen.update(text=self.text(), details=self.detailedText()) or 0)
    old = sys.excepthook
    hook = install_excepthook()
    try:
        try:
            raise RuntimeError("boom from a handler")
        except RuntimeError:
            hook(*sys.exc_info())
    finally:
        sys.excepthook = old
    assert seen["text"] == "OpenRevu hit an unexpected problem." and "boom from a handler" in seen["details"]


def test_import_btx_from_the_menu(win, tmp_path, monkeypatch):
    from tests.test_btx import RECT, item, write
    w = win
    w.chest.path = str(tmp_path / "tc.json"); w.chest.items = {}
    p = write(tmp_path, [item("Rect", RECT), item("Stamp", "<</Subtype/Stamp>>")])
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (p, "")))
    shown = {}
    monkeypatch.setattr(QtWidgets.QMessageBox, "exec_", lambda self: shown.update(text=self.text(), details=self.detailedText()) or 0)
    w.import_btx()
    assert shown["text"] == "1 tool(s) imported, 1 skipped." and "Stamp type cannot be a tool" in shown["details"]
    mine = w.chest_my
    assert [mine.child(i).text(0) for i in range(mine.childCount())] == ["Rect"]
    bad = tmp_path / "bad.btx"; bad.write_text("not xml")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getOpenFileName", staticmethod(lambda *a, **k: (str(bad), "")))
    warned = []
    monkeypatch.setattr(QtWidgets.QMessageBox, "warning", staticmethod(lambda *a, **k: warned.append(a[2])))
    w.import_btx()
    assert warned and "not a readable tool set" in warned[0]


# ---------- Copy Text tool and following links ----------
def test_copy_text_tool(win):
    w = win
    QtWidgets.QApplication.clipboard().clear()
    w.doc.doc[0].insert_text((100, 300), "Fire door FD30 rated", fontsize=12)
    w.cv.invalidate()
    w.set_tool("CopyText")
    drag(w, 0, (90, 285), (300, 310))
    assert QtWidgets.QApplication.clipboard().text() == "Fire door FD30 rated"
    assert "Copied 20 characters" in w.statusBar().currentMessage()
    w.set_tool("CopyText"); drag(w, 0, (400, 500), (500, 560))                    # a region without text
    assert "no text in that region" in w.statusBar().currentMessage() and QtWidgets.QApplication.clipboard().text() == "Fire door FD30 rated"
    assert w.doc.markups() == []


def test_clicking_links_follows_page_links_and_opens_only_safe_web_links(win, monkeypatch):
    w = win
    w.doc.add_link_goto(0, fitz.Rect(100, 100, 200, 130), 2)
    w.doc.add_link_uri(0, fitz.Rect(100, 200, 200, 230), "https://example.org/x")
    w.doc.add_link_uri(0, fitz.Rect(100, 300, 200, 330), "file:///etc/passwd")
    w.doc.add_link_uri(0, fitz.Rect(100, 400, 200, 430), "javascript:alert(1)")
    opened = []
    monkeypatch.setattr(QtGui.QDesktopServices, "openUrl", staticmethod(lambda url: opened.append(url.toString()) or True))
    w.cv.set_zoom(0.5); w.cv.goto_page(0)
    for y in (115, 215, 315, 415, 600):                                              # every click point is visible
        assert w.cv.viewport().rect().contains(vp_pos(w, 0, 150, y)), y
    for tool in ("Select", "Pan"):
        w.set_tool(tool)
        w.cv.goto_page(0); click(w, 0, 150, 115)
        assert w.cv.current_page() == 2 and "Went to page 3" in w.statusBar().currentMessage()
    w.cv.goto_page(0)
    click(w, 0, 150, 215); assert opened == ["https://example.org/x"]
    for y in (315, 415):
        click(w, 0, 150, y)
        assert "Did not open the link" in w.statusBar().currentMessage()
    assert opened == ["https://example.org/x"]                                      # nothing else was opened
    click(w, 0, 450, 600)                                                           # empty space: nothing happens
    assert opened == ["https://example.org/x"]
    # a drag is not a click: dragging over a link only pans
    w.set_tool("Pan"); w.cv.set_zoom(2.0); w.cv.goto_page(0)
    vp = w.cv.viewport(); p = vp_pos(w, 0, 150, 215)
    QtTest.QTest.mousePress(vp, QtCore.Qt.LeftButton, pos=p)
    QtWidgets.QApplication.sendEvent(vp, QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(p.x() + 30, p.y() + 30),
                                     QtCore.Qt.NoButton, QtCore.Qt.LeftButton, QtCore.Qt.NoModifier))
    QtTest.QTest.mouseRelease(vp, QtCore.Qt.LeftButton, pos=QtCore.QPoint(p.x() + 30, p.y() + 30))
    assert opened == ["https://example.org/x"]


# ---------- polish ----------
def test_pages_render_sharp_on_high_dpi_screens(win, monkeypatch):
    w = win
    base = w.cv._pix[0].pixmap()
    assert base.devicePixelRatio() == 1.0
    monkeypatch.setattr(type(w.cv), "devicePixelRatioF", lambda self: 2.0)
    w.cv.relayout()
    sharp = w.cv._pix[0].pixmap()
    assert sharp.devicePixelRatio() == 2.0 and sharp.width() == pytest.approx(2 * base.width(), abs=2)
    assert w.cv._pix[0].boundingRect().width() == pytest.approx(base.width(), abs=1)         # the size on screen is unchanged
    w.set_tool("Rectangle"); drag(w, 0, (100, 150), (200, 220))                             # and the mouse maps to the same place
    assert tuple(w.doc.markups()[0].rect) == pytest.approx((99, 149, 201, 221), abs=3)


def test_window_layout_is_restored_on_the_next_start(app, tmp_path):
    from openrevu.gui import Prefs
    prefs = Prefs(); assert prefs.mem == {}                                                  # in memory during tests
    w = Main(prefs=prefs); w.resize(1111, 777); w.show(); w.left_panels.dock.hide(); app.processEvents()
    w.close()
    assert prefs.get("geometry") is not None and prefs.get("state") is not None
    w2 = Main(prefs=prefs); w2.show(); app.processEvents()
    assert abs(w2.width() - 1111) <= 4 and abs(w2.height() - 777) <= 4
    d = fitz.open(); d.new_page(); p = str(tmp_path / "a.pdf"); d.save(p)
    w3 = Main(prefs=Prefs())                                                                 # a fresh profile gets the defaults
    assert w3.width() == 1480


def test_long_markup_text_is_readable_in_a_tooltip(win):
    w = win
    w.doc.add_rect(0, fitz.Rect(10, 10, 60, 60)); w.doc.markups()[0].set_comment("A very long comment " * 20); w._after_change()
    item = w.mk_table.item(0, 5)
    assert item.toolTip() == "A very long comment " * 20 and w.mk_table.textElideMode() == QtCore.Qt.ElideRight
    assert w.mk_table.columnWidth(5) >= 200


def test_custom_numbers_round_trip_and_losing_focus_changes_nothing(win):
    from openrevu.gui import custom_text
    assert [custom_text(v) for v in (1234567.0, 0.1, 12.5, 1e20, None, "", "text", 3, 1e-7, 123456789012345678.0)] == [
        "1234567", "0.1", "12.5", "1e+20", "", "", "text", "3", "1e-07", "1.2345678901234568e+17"]
    w = win
    w.doc.add_column("Qty", "number"); w.doc.add_rect(0, fitz.Rect(10, 10, 60, 60)); w._after_change()
    w.cv.select(w.doc.markups()[0])
    ed = w.p_custom_editors["Qty"][1]
    ed.setText("1234567"); ed.editingFinished.emit()
    assert w.doc.markups()[0].custom()["Qty"] == 1234567.0 and ed.text() == "1234567"
    w._load_props()
    assert ed.text() == "1234567"                                           # not 1.23457e+06
    steps, modified = w.doc.undo_steps, w.doc.modified
    for _ in range(3):
        ed.editingFinished.emit()                                           # focus out with no change
    assert w.doc.markups()[0].custom()["Qty"] == 1234567.0                  # the value is exact
    assert w.doc.undo_steps == steps and w.doc.modified == modified         # and no undo step was added
    row = [w.mk_table.item(0, c).text() for c in range(w.mk_table.columnCount())]
    assert row[-1] == "1234567"
    ed.setText("1234568"); ed.editingFinished.emit()
    assert w.doc.markups()[0].custom()["Qty"] == 1234568.0 and w.doc.undo_steps == steps + 1


# ---------- third-review regressions: straight drags ----------
@pytest.mark.parametrize("tool", ["Rectangle", "Ellipse", "Cloud", "Highlight", "Underline", "Strikeout", "Squiggly", "Text", "Callout",
                                  "Redact", "RectArea", "EllipseArea", "Viewport", "Snapshot", "CopyText", "Link", "Image", "Stamp", "Signature"])
@pytest.mark.parametrize("a,b", [((100, 150), (260, 150)), ((100, 150), (100, 320))])        # exactly horizontal, exactly vertical
def test_a_straight_drag_gives_a_message_not_an_error(win, tool, a, b):
    if tool in ("Stamp", "Signature", "Image") and a[0] == b[0]:
        pytest.skip("a drag narrower than 20 points is a click for these tools (tested separately)")
    w = win                                       # a dialog or an unhandled exception would fail the test (see conftest)
    n = len(w.doc.markups())
    w.set_tool(tool); drag(w, 0, a, b)
    assert len(w.doc.markups()) == n and "width and some height" in w.statusBar().currentMessage()
    assert w.doc.viewports == [] and w.doc.links(0) == []


def test_straight_drags_still_work_for_tools_that_need_no_area(win):
    w = win
    for tool in ("Line", "Arrow"):
        w.set_tool(tool); drag(w, 0, (100, 150), (260, 150))
    w.set_tool("Length"); w.doc.set_scale(__import__("openrevu.core", fromlist=["Scale"]).Scale("ft", 1 / 12))
    assert [m.kind for m in w.doc.markups()] == ["Line", "Line"]


def test_a_narrow_drag_places_stamps_and_signatures_like_a_click(win):
    w = win
    w.set_tool("Stamp"); drag(w, 0, (100, 150), (100, 320))
    w.set_tool("Signature"); drag(w, 0, (300, 150), (300, 320))
    assert sorted(m.subject for m in w.doc.markups()) == ["Signature", "Stamp"]


@pytest.fixture
def signed_win(app, signed_pdf):
    w = Main(signed_pdf); w.show()
    app.processEvents()
    return w


def answer_with(monkeypatch, label):
    """Answer the next custom QMessageBox with the button called `label`; return what the box showed."""
    seen = {"asked": 0}

    def exec_(self):
        seen["asked"] += 1
        seen.update(text=self.text(), default=self.defaultButton().text())
        self._clicked = next(b for b in self.buttons() if b.text() == label)
        return 0
    monkeypatch.setattr(QtWidgets.QMessageBox, "exec_", exec_)
    monkeypatch.setattr(QtWidgets.QMessageBox, "clickedButton", lambda self: getattr(self, "_clicked", None))
    return seen


def test_opening_a_signed_pdf_says_saving_breaks_the_signatures(signed_win):
    assert "digitally signed" in signed_win.statusBar().currentMessage()


def test_saving_a_signed_pdf_in_place_asks_first_and_defaults_to_save_as(signed_win, signed_pdf, monkeypatch, tmp_path):
    w = signed_win
    original = Path(signed_pdf).read_bytes()
    w.doc.add_rect(0, fitz.Rect(100, 100, 200, 200))

    seen = answer_with(monkeypatch, "Cancel")
    w.save()
    assert seen["asked"] == 1 and "signatures" in seen["text"]
    assert seen["default"] == "Save As…"
    assert Path(signed_pdf).read_bytes() == original and w.doc.modified

    answer_with(monkeypatch, "Save As…")
    copy = str(tmp_path / "marked-up.pdf")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (copy, "")))
    w.save()
    assert Path(signed_pdf).read_bytes() == original
    assert w.doc.path == copy and len(Document(copy).markups()) == 1


def test_save_anyway_overwrites_a_signed_pdf_and_asks_only_once(signed_win, signed_pdf, monkeypatch):
    w = signed_win
    w.doc.add_rect(0, fitz.Rect(100, 100, 200, 200))
    seen = answer_with(monkeypatch, "Save anyway")
    w.save()
    assert seen["asked"] == 1 and len(Document(signed_pdf).markups()) == 1
    assert not w.doc.signed      # the in-place save rewrote the file: its signatures are broken

    w.doc.add_rect(0, fitz.Rect(300, 300, 400, 400))
    w.save()
    assert seen["asked"] == 1 and len(Document(signed_pdf).markups()) == 2


def test_after_save_as_a_signed_pdf_saves_to_the_copy_without_asking(signed_win, signed_pdf, monkeypatch, tmp_path):
    w = signed_win
    original = Path(signed_pdf).read_bytes()
    copy = str(tmp_path / "copy.pdf")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (copy, "")))
    w.save_as()
    seen = answer_with(monkeypatch, "Cancel")
    w.doc.add_rect(0, fitz.Rect(100, 100, 200, 200))
    w.save()
    assert seen["asked"] == 0 and len(Document(copy).markups()) == 1
    assert Path(signed_pdf).read_bytes() == original


def test_save_as_from_the_close_question_renames_no_other_tab(signed_win, monkeypatch, tmp_path):
    w = signed_win
    other = tmp_path / "other.pdf"
    d = fitz.open(); d.new_page(); d.save(other)
    w.open(str(other))                                  # the signed tab is now in the background
    w.tabs.widget(0).doc.add_rect(0, fitz.Rect(100, 100, 200, 200))
    monkeypatch.setattr(QtWidgets.QMessageBox, "question", staticmethod(lambda *a, **k: QtWidgets.QMessageBox.Save))
    answer_with(monkeypatch, "Save As…")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (str(tmp_path / "copy.pdf"), "")))
    w.close_tab(0)
    assert [w.tabs.tabText(i) for i in range(w.tabs.count())] == ["other.pdf"]


def test_a_recovered_signed_pdf_does_not_offer_its_signed_original_as_the_file_name(signed_win, signed_pdf, monkeypatch, tmp_path):
    w = signed_win
    w.doc.path, w.doc.suggested_path = None, signed_pdf   # what offer_recovery sets up
    asked = {}
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName",
                        staticmethod(lambda parent, title, start, *a: asked.update(start=start) or ("", "")))
    w.save()
    assert asked["start"] != signed_pdf


def _copy_commands(w, monkeypatch):
    """The commands that write a PDF to a path the user picks, with their other questions answered."""
    monkeypatch.setattr(QtWidgets.QInputDialog, "getText", staticmethod(lambda *a, **k: ("secret", True)))
    monkeypatch.setattr(QtWidgets.QInputDialog, "getItem", staticmethod(lambda parent, title, label, items, *a, **k: (items[0], True)))
    monkeypatch.setattr(type(w), "_ask_pages", lambda self, *a, **k: [0])
    return {"save_as": w.save_as, "save_encrypted": w.save_encrypted, "optimize": w.optimize,
            "extract_pages": w.extract_pages, "export_summary_pdf": w.export_summary_pdf}


@pytest.mark.parametrize("command", ["save_as", "save_encrypted", "optimize", "extract_pages", "export_summary_pdf"])
def test_a_copy_command_asks_before_it_overwrites_the_signed_original(signed_win, signed_pdf, monkeypatch, tmp_path, command):
    """Issue #35: only Save asked; the other commands rewrote a signed original that the user picked as the destination."""
    w = signed_win
    run = _copy_commands(w, monkeypatch)[command]
    original = Path(signed_pdf).read_bytes()
    picks = [signed_pdf]
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (picks.pop(0), "")))

    seen = answer_with(monkeypatch, "Cancel")
    run()
    assert seen["asked"] == 1 and "signatures" in seen["text"]
    assert Path(signed_pdf).read_bytes() == original

    copy = str(tmp_path / "copy.pdf")
    picks[:] = [signed_pdf, copy]                        # "Save As…" asks for another file
    seen = answer_with(monkeypatch, "Save As…")
    run()
    assert seen["asked"] == 1 and picks == [] and os.path.exists(copy)
    assert Path(signed_pdf).read_bytes() == original


def test_save_as_from_the_signed_question_asks_again_if_the_original_is_picked(signed_win, signed_pdf, monkeypatch, tmp_path):
    w = signed_win
    original = Path(signed_pdf).read_bytes()
    w.doc.add_rect(0, fitz.Rect(100, 100, 200, 200))
    copy = str(tmp_path / "copy.pdf")
    picks = [signed_pdf, copy]
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (picks.pop(0), "")))
    seen = answer_with(monkeypatch, "Save As…")
    w.save()
    assert seen["asked"] == 2 and picks == [] and w.doc.path == copy
    assert Path(signed_pdf).read_bytes() == original


def test_a_copy_command_saves_over_the_signed_original_when_told_to(signed_win, signed_pdf, monkeypatch):
    w = signed_win
    original = Path(signed_pdf).read_bytes()
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (signed_pdf, "")))
    seen = answer_with(monkeypatch, "Save anyway")
    _copy_commands(w, monkeypatch)["optimize"]()
    assert seen["asked"] == 1 and Path(signed_pdf).read_bytes() != original


@pytest.mark.parametrize("command", ["save_encrypted", "optimize", pytest.param(
    "export_pdfa", marks=pytest.mark.skipif(not pdfa.available(), reason="Ghostscript not installed"))])
def test_save_after_a_copy_replaced_the_signed_original_does_not_ask_about_signatures(signed_win, signed_pdf, monkeypatch,
                                                                                      command):
    """Issue #82: the copy is a full rewrite, so the file has no intact signatures left. Save still names the copy (#58)."""
    w = signed_win
    run = {**_copy_commands(w, monkeypatch), "export_pdfa": w.export_pdfa}[command]
    for name in ("information", "warning"):             # the PDF/A report shown after the export
        monkeypatch.setattr(QtWidgets.QMessageBox, name, staticmethod(lambda *a, **k: None))
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (signed_pdf, "")))
    answer_with(monkeypatch, "Save anyway")
    run()
    seen = answer_with(monkeypatch, "Cancel")
    w.save()
    assert seen["asked"] == 1 and seen["text"].startswith("You replaced this file with")


def test_a_copy_command_to_another_file_does_not_ask(signed_win, monkeypatch, tmp_path):
    w = signed_win
    copy = str(tmp_path / "copy.pdf")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (copy, "")))
    seen = answer_with(monkeypatch, "Cancel")
    _copy_commands(w, monkeypatch)["optimize"]()
    assert seen["asked"] == 0 and os.path.exists(copy)


def test_a_signed_pdf_that_must_be_saved_as_a_copy_skips_the_signed_question(signed_win, signed_pdf, monkeypatch, tmp_path):
    w = signed_win
    w.doc.save_as_required = True                       # what a restricted PDF sets on open
    original = Path(signed_pdf).read_bytes()
    w.doc.add_rect(0, fitz.Rect(100, 100, 200, 200))
    seen = answer_with(monkeypatch, "Save anyway")      # "Save anyway" would overwrite a file that must stay as issued
    copy = str(tmp_path / "copy.pdf")
    monkeypatch.setattr(QtWidgets.QFileDialog, "getSaveFileName", staticmethod(lambda *a, **k: (copy, "")))
    w.save()
    assert seen["asked"] == 0 and Path(signed_pdf).read_bytes() == original
    assert w.doc.path == copy and len(Document(copy).markups()) == 1


# ---------- Markups List refresh cost (issue #10) ----------
def _count_refreshes(monkeypatch):
    """Each Markups List refresh measures the markups once (Document.measured). Returns the call list."""
    calls = []
    real = Document.measured
    monkeypatch.setattr(Document, "measured", lambda self, *a: calls.append(1) or real(self, *a))
    return calls


def _settle(timer):
    while timer.isActive():
        QtTest.QTest.qWait(20)


def test_typing_in_the_filter_rebuilds_the_list_once(win, monkeypatch):
    w = win
    w.doc.add_rect(0, fitz.Rect(100, 200, 200, 260)); w.doc.add_rect(0, fitz.Rect(300, 200, 400, 260))
    w.doc.markups()[0].set_comment("electrical"); w._after_change()
    assert w.mk_table.rowCount() == 2
    calls = _count_refreshes(monkeypatch)
    QtTest.QTest.keyClicks(w.mk_filter, "electrical")        # 10 characters
    assert calls == [] and w.mk_table.rowCount() == 2       # nothing rebuilt while typing
    _settle(w.mk_filter_timer)
    assert calls == [1] and w.mk_table.rowCount() == 1
    QtTest.QTest.keyClicks(w.mk_filter, "x")
    QtTest.QTest.keyClick(w.mk_filter, QtCore.Qt.Key_Return)  # Enter applies the filter at once
    assert calls == [1, 1] and w.mk_table.rowCount() == 0 and not w.mk_filter_timer.isActive()
    w.mk_status.setCurrentIndex(1)                            # the status filter stays immediate
    assert calls == [1, 1, 1]


def test_hidden_markups_list_is_not_rebuilt_until_shown(win, monkeypatch, app):
    w = win
    w.show_panel("Measurements")
    w.doc.add_length(0, [(10, 100), (160, 100)]); w._after_change()
    assert w.mk_table.rowCount() == 1 and w.meas_table.rowCount() == 1
    w.bottom_panels.dock.hide(); w.right_panels.dock.hide(); app.processEvents()
    calls = _count_refreshes(monkeypatch)
    w.doc.delete(w.doc.markups()[0]); w.doc.add_rect(0, fitz.Rect(100, 200, 200, 260)); w._after_change()
    assert calls == []
    assert w.mk_table.rowCount() == 0 and w._rows == []       # no stale rows to select while hidden
    w.bottom_panels.dock.show(); app.processEvents()
    assert calls == [1] and w.mk_table.rowCount() == 1 and w._rows[0].kind == w.doc.markups()[0].kind
    assert "no measurements yet" in w.totals.text()
    w.right_panels.dock.show(); app.processEvents()                  # the Measurements table is filled once its dock is back
    assert calls == [1, 1] and w.meas_table.rowCount() == 0
    w._after_change(); w.bottom_panels.dock.show(); app.processEvents()
    assert calls == [1, 1, 1]                                 # shown and up to date: no extra rebuild
    w.show_panel("Properties"); w.doc.add_length(0, [(10, 300), (160, 300)]); w._after_change()
    assert w.meas_table.rowCount() == 0                       # the Measurements tab is behind another tab
    w.show_panel("Measurements")
    assert calls == [1, 1, 1, 1, 1] and w.meas_table.rowCount() == 1


def test_showing_the_measurements_tab_keeps_the_markups_list_selection(win, app):
    """Only the stale part is filled: the Markups List the user is working in is not rebuilt."""
    w = win
    w.show_panel("Properties"); w.doc.add_length(0, [(10, 100), (160, 100)]); w._after_change()
    w.mk_table.selectRow(0); app.processEvents()
    rows_before = w._rows
    w.show_panel("Measurements"); app.processEvents()
    assert w.meas_table.rowCount() == 1
    assert w._rows is rows_before and [r.row() for r in w.mk_table.selectionModel().selectedRows()] == [0]


def test_edits_do_not_read_sheets_while_the_sheets_panel_is_not_shown(win, monkeypatch):
    w = win
    calls = []
    real = Document.sheet_table
    monkeypatch.setattr(Document, "sheet_table", lambda self, *a, **k: calls.append(1) or real(self, *a, **k))
    w.show_panel("Thumbnails")
    w.doc.add_rect(0, fitz.Rect(100, 200, 200, 260)); w._after_change()
    assert calls == []
    w.show_panel("Sheets")
    calls.clear(); w._after_change()
    assert calls == [1]
    w.left_panels.dock.hide(); calls.clear(); w._after_change()
    assert calls == []


# ---------- look: theme tokens, compact density (issue #96) ----------

def test_tool_group_buttons_are_icon_only_and_narrow(win):
    assert win.group_buttons
    for title, btn in win.group_buttons.items():
        assert btn.toolButtonStyle() == QtCore.Qt.ToolButtonIconOnly, title
        assert btn.sizeHint().width() < 60, f"{title} button is {btn.sizeHint().width()} px wide"


def test_main_toolbar_uses_16_px_icons_in_compact_buttons(win):
    tb = win.findChild(QtWidgets.QToolBar, "Main")
    assert tb.iconSize() == QtCore.QSize(16, 16)
    assert tb.widgetForAction(win.tool_actions["Select"]).sizeHint().height() <= 26


def test_the_application_font_is_the_theme_size(win, app):
    assert app.font().pointSizeF() == theme.FONT_PT == 9


def test_switching_theme_changes_the_palette_and_survives_a_restart(win, app, default_theme_after):
    from openrevu.gui import Prefs
    assert win.palette().window().color().name() == theme.DARK.window      # dark is the default
    prefs = Prefs()
    w = Main(prefs=prefs)
    w.set_theme("light")
    assert w.palette().window().color().name() == theme.LIGHT.window
    assert prefs.get("theme") == "light"
    theme.apply(app, "dark")                                               # a new process starts dark
    again = Main(prefs=prefs)
    assert again.palette().window().color().name() == theme.LIGHT.window
    assert again.theme_actions["light"].isChecked() and not again.theme_actions["dark"].isChecked()


def test_view_menu_theme_action_switches_the_window_live(win, app, default_theme_after):
    win.theme_actions["light"].trigger()
    app.processEvents()
    assert win.palette().window().color().name() == theme.LIGHT.window
    assert win.cv.backgroundBrush().color().name() == theme.LIGHT.canvas
    assert win.btn_stroke.grab().toImage().pixelColor(0, 10).name() == theme.LIGHT.border     # the swatch border follows the theme


def test_theme_switch_reaches_every_open_canvas(win, app, tmp_path, default_theme_after):
    second = tmp_path / "b.pdf"
    d = fitz.open(); d.new_page(); d.save(second)
    win.open(str(second))
    assert len(list(win._canvases())) == 2
    theme.apply(app, "light")                  # the application alone: no per-widget repaint list is involved
    app.processEvents()
    assert [cv.backgroundBrush().color().name() for cv in win._canvases()] == [theme.LIGHT.canvas] * 2


def test_canvases_lists_only_document_tabs_in_order(win, tmp_path):
    second = tmp_path / "b.pdf"
    d = fitz.open(); d.new_page(); d.save(second)
    win.open(str(second))
    assert [cv.doc.path for cv in win._canvases()] == [str(tmp_path / "a.pdf"), str(second)]


def test_uncalibrated_page_shows_the_scale_as_not_set(win):
    """Issue #100: an uncalibrated page showed 'Scale: 1 in = 0.08333 ft', which reads like a real scale."""
    assert win.lbl_scale.text() == "Scale: not set"


def test_calibrated_page_shows_the_scale_architecturally(win):
    from openrevu.core import Scale
    win.doc.set_scale(Scale.from_ratio(0.25, 1, "ft"), page=0)
    win._after_change()
    assert win.lbl_scale.text() == "Scale: 1 in = 4'-0\""
    win.cv.goto_page(1)                      # page 2 has no scale of its own
    assert win.lbl_scale.text() == "Scale: not set"


def test_moving_the_cursor_over_a_page_shows_its_position_in_the_status_bar(win):
    from tests.test_canvas import move_mouse
    w = win
    w.cv.set_zoom(1.0)
    move_mouse(w.cv, vp_pos(w, 0, 144, 72))
    assert w.lbl_coords.text() == "(2.00, 1.00)"
    move_mouse(w.cv, vp_pos(w, 0, 216, 144))
    assert w.lbl_coords.text() == "(3.00, 2.00)"
    QtWidgets.QApplication.sendEvent(w.cv.viewport(), QtCore.QEvent(QtCore.QEvent.Leave))
    assert w.lbl_coords.text() == ""


def test_back_returns_to_the_view_before_a_jump_and_forward_redoes_it(win):
    w = win
    bar = w.nav_bar
    start = w.cv.view()
    assert not bar.back_btn.isEnabled()
    w.thumbs.itemClicked.emit(w.thumbs.item(2))                  # a click on a thumbnail jumps to its page
    assert w.cv.current_page() == 2 and bar.back_btn.isEnabled() and not bar.forward_btn.isEnabled()
    bar.back_btn.click()
    assert w.cv.view() == start and bar.forward_btn.isEnabled() and not bar.back_btn.isEnabled()
    bar.forward_btn.click()
    assert w.cv.current_page() == 2 and bar.back_btn.isEnabled()


def test_a_search_hit_is_a_jump(win):
    w = win
    start = w.cv.view()
    w.cv.goto_page(0)
    w.search_edit.setText("Sheet 3"); w.do_search(); w.next_hit()
    assert w.cv.current_page() == 2
    while w.nav_bar.back_btn.isEnabled():
        w.nav_bar.back_btn.click()
    assert w.cv.view() == start


def test_each_document_keeps_its_own_history(win, tmp_path):
    w = win
    w.cv.goto_page(2)
    d = fitz.open(); d.new_page(); d.new_page(); other = str(tmp_path / "b.pdf"); d.save(other)
    w.open(other)
    assert not w.nav_bar.back_btn.isEnabled() and w.nav_bar.page_box.text() == "1 (1 of 2)"
    w.tabs.setCurrentIndex(0)
    assert w.nav_bar.back_btn.isEnabled() and w.nav_bar.page_box.text() == "3 (3 of 3)"


def test_the_navigation_bar_sits_under_the_workspace_and_replaces_the_toolbar_controls(win):
    w = win
    assert w.nav_bar.isVisible()
    assert w.nav_bar.geometry().top() >= w.stack.geometry().bottom()           # under the workspace
    assert w.nav_bar.geometry().bottom() <= w.bottom_panels.dock.geometry().top() or w.bottom_panels.dock.isHidden()
    toolbar_widgets = {type(b).__name__ for b in w.findChild(QtWidgets.QToolBar, "Main").findChildren(QtWidgets.QWidget)}
    assert "QComboBox" not in toolbar_widgets and "QSpinBox" not in toolbar_widgets      # zoom and page boxes moved
    w.close_tab(0)
    assert not w.nav_bar.isVisible()                                            # nothing to navigate on the start page


def test_view_menu_has_first_last_back_and_forward(win):
    w = win
    view = next(a.menu() for a in w.menuBar().actions() if a.text() == "&View")
    act = {a.text(): a for a in view.actions()}
    act["Last page"].trigger()
    assert w.cv.current_page() == 2
    act["Back"].trigger()
    assert w.cv.current_page() == 0
    act["Forward"].trigger()
    act["First page"].trigger()
    assert w.cv.current_page() == 0
    assert act["Back"].shortcut().toString() == "Alt+Left" and act["Last page"].shortcut().toString() == "Ctrl+End"


def test_deleting_the_current_page_of_a_document_that_fits_in_view_does_not_raise(win):
    w = win
    w.cv.set_zoom(0.15)                              # all three pages fit: no scroll event corrects the current page
    w.cv.goto_page(2)
    w._structural(w.doc.delete_pages, [2])           # raised IndexError from the navigation bar and opened the error dialog
    assert w.cv.current_page() == 1 and w.nav_bar.page_box.text() == "2 (2 of 2)"


def test_undoing_an_insert_while_on_the_inserted_end_of_a_short_document_does_not_raise(win):
    w = win
    w.cv.set_zoom(0.15)
    w._structural(w.doc.insert_blank, 3)
    w.cv.goto_page(3)
    w.undo()
    p = w.cv.current_page()
    assert p < w.doc.page_count and w.nav_bar.page_box.text() == f"{p + 1} ({p + 1} of 3)"


def test_back_after_inserting_a_page_does_not_land_on_the_wrong_sheet(win):
    w = win
    w.cv.goto_page(1)
    w.cv.goto_page(2)
    assert w.nav_bar.back_btn.isEnabled()
    w._structural(w.doc.insert_blank, 0)             # every sheet moved down one: the saved page numbers are stale
    assert not w.nav_bar.back_btn.isEnabled() and not w.nav_bar.forward_btn.isEnabled()


def test_the_pointer_position_has_a_fixed_width_so_the_scale_beside_it_does_not_move(win):
    from tests.test_canvas import move_mouse
    w = win
    app = QtWidgets.QApplication.instance()
    w.cv.set_zoom(1.0)
    scale_x = []
    for pt in [(1, 1), (300, 500), (600, 780)]:
        move_mouse(w.cv, vp_pos(w, 0, *pt)); app.processEvents()
        scale_x.append((w.lbl_coords.width(), w.lbl_scale.geometry().left()))
    cleared = QtCore.QEvent(QtCore.QEvent.Leave)
    QtWidgets.QApplication.sendEvent(w.cv.viewport(), cleared); app.processEvents()
    scale_x.append((w.lbl_coords.width(), w.lbl_scale.geometry().left()))
    assert len(set(scale_x)) == 1
    widest = w.lbl_coords.fontMetrics().horizontalAdvance("(000.00, 000.00)")      
    assert w.lbl_coords.width() >= widest


def test_setting_a_scale_by_ratio_updates_the_scale_shown_at_once(win, monkeypatch):
    w = win
    assert w.lbl_scale.text() == "Scale: not set"
    monkeypatch.setattr(w, "_form_dialog", lambda *a, **k: {"Paper inches": "0.25", "Real length": "1", "Unit": "ft"})
    monkeypatch.setattr(QtWidgets.QInputDialog, "getItem", staticmethod(lambda *a, **k: ("This page", True)))
    w.scale_ratio()
    assert w.lbl_scale.text() == "Scale: 1 in = 4'-0\"" and w.nav_bar.scale_lbl.text() == "1 in = 4'-0\""
