"""Canvas rendering and zoom: memory at high zoom, zoom anchoring and debounced wheel zoom."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import fitz
import pytest

pytest.importorskip("PyQt5")
from PyQt5 import QtCore, QtGui, QtTest, QtWidgets

from openrevu.canvas import ZOOM_MAX, Canvas
from openrevu.core import Document

E_SIZE = (2592, 1728)   # a 36 x 24 in sheet, in points


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def make_canvas(tmp_path, pages=(E_SIZE,), draw=None):
    d = fitz.open()
    for w, h in pages:
        p = d.new_page(width=w, height=h)
        if draw:
            draw(p)
    path = tmp_path / "sheet.pdf"; d.save(path)
    cv = Canvas(Document(str(path)))
    cv.resize(1300, 900); cv.show()
    QtWidgets.QApplication.processEvents()
    return cv


def pixmap_bytes(cv):
    total = 0
    for it in cv.scene().items():
        if isinstance(it, QtWidgets.QGraphicsPixmapItem):
            pm = it.pixmap()
            total += pm.width() * pm.height() * pm.depth() // 8
    return total


def test_zooming_to_800_percent_on_a_large_sheet_keeps_pixmaps_small(app, tmp_path, monkeypatch):
    monkeypatch.setattr(Canvas, "devicePixelRatioF", lambda self: 2.0)
    cv = make_canvas(tmp_path)
    cv.set_zoom(ZOOM_MAX)
    assert cv.zoom == ZOOM_MAX
    assert pixmap_bytes(cv) < 200 * 1024 ** 2


def ink_at(cv, pno, pt):
    """Darkness (0 = white, 255 = black) of the screen pixel showing PDF point pt on page pno."""
    QtWidgets.QApplication.processEvents()
    pos = cv.mapFromScene(cv._to_scene(pno, pt))
    assert cv.viewport().rect().contains(pos), pos
    return 255 - cv.viewport().grab().toImage().pixelColor(pos).lightness()


def grid(page):
    """1 pt black lines: horizontal at y = 300, 1400; vertical at x = 200, 2400."""
    w, h = page.rect.width, page.rect.height
    for y in (300, 1400):
        page.draw_line((0, y), (w, y), width=1)
    for x in (200, 2400):
        page.draw_line((x, 0), (x, h), width=1)


@pytest.mark.parametrize("rotation", [0, 90])
def test_at_high_zoom_what_is_on_screen_is_sharp_also_after_scrolling(app, tmp_path, rotation):
    def draw(p):
        grid(p); p.set_rotation(rotation)
    cv = make_canvas(tmp_path, draw=draw)
    cv.set_zoom(8.0)
    # PDF points on the lines, in the page's displayed (rotated) coordinates
    pts = [fitz.Point(200, 300), fitz.Point(2400, 300), fitz.Point(2400, 1400)]   # then across, then down
    page = cv.doc.doc[0]
    for unrot in pts:
        pt = unrot * page.rotation_matrix
        cv.centerOn(cv._to_scene(0, (pt.x, pt.y)))
        assert ink_at(cv, 0, (pt.x, pt.y)) > 200        # a crisp black 8 px line, not a blurred grey one


def pdf_under(cv, pos):
    """(page, PDF point) at viewport position pos"""
    sp = cv.mapToScene(pos)
    pno = cv.page_at(sp)
    return pno, cv._to_pdf(pno, sp)


def moved(cv, pos, where):
    """How far, in screen pixels, the PDF point `where` (from pdf_under) now is from viewport position pos."""
    at = cv.viewportTransform().map(cv._to_scene(*where))
    return max(abs(at.x() - pos.x()), abs(at.y() - pos.y()))


@pytest.mark.parametrize("start, end", [(1.0, 3.0), (3.0, 8.0), (4.0, 1.5)])
def test_zoom_keeps_the_point_under_the_anchor_in_place(app, tmp_path, start, end):
    cv = make_canvas(tmp_path)
    cv.set_zoom(start)
    cv.centerOn(cv._to_scene(0, (1300, 860)))
    anchor = QtCore.QPoint(400, 300)
    pt = pdf_under(cv, anchor)
    cv.set_zoom(end, anchor=anchor)
    assert moved(cv, anchor, pt) < 2


def test_zoom_without_an_anchor_keeps_the_viewport_centre_in_place(app, tmp_path):
    cv = make_canvas(tmp_path)
    cv.set_zoom(2.0)
    cv.centerOn(cv._to_scene(0, (1800, 1000)))
    centre = cv.viewport().rect().center()
    pt = pdf_under(cv, centre)
    cv.set_zoom(5.0)
    assert moved(cv, centre, pt) < 2


def ctrl_wheel(cv, pos):
    ev = QtGui.QWheelEvent(QtCore.QPointF(pos), QtCore.QPointF(cv.viewport().mapToGlobal(pos)), QtCore.QPoint(0, 0),
                           QtCore.QPoint(0, 120), QtCore.Qt.NoButton, QtCore.Qt.ControlModifier,
                           QtCore.Qt.NoScrollPhase, False)
    QtWidgets.QApplication.sendEvent(cv.viewport(), ev)


def test_rapid_ctrl_wheel_zooms_at_the_cursor_with_a_single_full_render(app, tmp_path, monkeypatch):
    cv = make_canvas(tmp_path, pages=[E_SIZE] * 3)   # wider than the viewport, so it can scroll sideways
    cv.goto_page(1)
    layouts, renders = [], []
    real_relayout, real_render = Canvas.relayout, cv.doc.render
    monkeypatch.setattr(Canvas, "relayout", lambda self: layouts.append(1) or real_relayout(self))
    monkeypatch.setattr(cv.doc, "render", lambda *a, **k: renders.append(a[0]) or real_render(*a, **k))
    anchor = QtCore.QPoint(500, 300)
    pt = pdf_under(cv, anchor)
    for _ in range(10):
        ctrl_wheel(cv, anchor)
        QtWidgets.QApplication.processEvents()
    assert layouts == [] and renders == []                # the existing picture is only scaled meanwhile
    assert moved(cv, anchor, pt) < 2
    QtTest.QTest.qWait(400)
    assert len(layouts) == 1
    shown = [it for it in cv.scene().items() if isinstance(it, QtWidgets.QGraphicsPixmapItem)]
    assert len(renders) == len(shown)                     # every render is on screen: none was thrown away
    assert cv.zoom == pytest.approx(1.25 * 1.15 ** 10)
    assert cv.transform().isIdentity()
    assert moved(cv, anchor, pt) < 2


def test_fit_page_shows_the_whole_current_page(app, tmp_path):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 3)
    cv.set_zoom(3.0)
    cv.goto_page(1, y_offset=300)
    cv.fit_page()
    assert cv.current_page() == 1
    shown = cv.mapFromScene(cv._rects[1]).boundingRect()
    assert cv.viewport().rect().contains(shown)


def test_an_edit_during_a_wheel_zoom_settles_it_at_once_instead_of_blanking_the_page(app, tmp_path):
    cv = make_canvas(tmp_path)
    cv.set_zoom(2.0)
    anchor = QtCore.QPoint(400, 300)
    ctrl_wheel(cv, anchor)
    cv.invalidate()                                       # e.g. a markup was just added
    assert cv.zoom == pytest.approx(2.0 * 1.15) and cv.transform().isIdentity()
    assert pixmap_bytes(cv) > 0


def test_ctrl_wheel_beyond_the_zoom_limit_does_nothing(app, tmp_path, monkeypatch):
    cv = make_canvas(tmp_path)
    cv.set_zoom(ZOOM_MAX)
    layouts, real_relayout = [], Canvas.relayout
    monkeypatch.setattr(Canvas, "relayout", lambda self: layouts.append(1) or real_relayout(self))
    ctrl_wheel(cv, QtCore.QPoint(400, 300))
    QtTest.QTest.qWait(300)
    assert layouts == [] and cv.zoom == ZOOM_MAX


def test_scrolling_with_the_wheel_during_a_wheel_zoom_settles_it_first(app, tmp_path):
    cv = make_canvas(tmp_path)
    cv.set_zoom(2.0)
    ctrl_wheel(cv, QtCore.QPoint(400, 300))
    pos = QtCore.QPointF(400, 300)
    QtWidgets.QApplication.sendEvent(cv.viewport(), QtGui.QWheelEvent(
        pos, QtCore.QPointF(cv.viewport().mapToGlobal(pos.toPoint())), QtCore.QPoint(), QtCore.QPoint(0, -120),
        QtCore.Qt.NoButton, QtCore.Qt.NoModifier, QtCore.Qt.NoScrollPhase, False))
    assert cv.zoom == pytest.approx(2.0 * 1.15) and cv.transform().isIdentity()
    assert pixmap_bytes(cv) > 0


def test_refind_walks_only_the_markups_page(app, tmp_path, monkeypatch):
    """Issue #10: after an edit the canvas found its selection again by building every markup of every page."""
    import openrevu.core as core
    cv = make_canvas(tmp_path, pages=((612, 792), (612, 792)))
    cv.doc.add_rect(0, fitz.Rect(100, 100, 200, 200))
    for i in range(20):
        cv.doc.add_rect(1, fitz.Rect(10 + i, 10, 60 + i, 60))
    target = cv.doc.markups()[0]
    built = []
    real = core.Markup.__init__
    monkeypatch.setattr(core.Markup, "__init__", lambda self, a, pno, *r, **k: built.append(pno) or real(self, a, pno, *r, **k))
    found = cv._refind(target)
    assert found is not None and found.xref == target.xref and found.page_no == 0
    assert built == [0]


def test_selection_on_a_deleted_page_is_dropped_on_reload(app, tmp_path):
    cv = make_canvas(tmp_path, pages=((612, 792), (612, 792)))
    cv.doc.add_rect(1, fitz.Rect(100, 100, 200, 200))
    cv.select(cv.doc.markups()[0])
    cv.doc.delete_pages([1])
    cv.reload()
    assert cv.selected is None


@pytest.mark.parametrize("change, new_page", [
    (lambda d: d.insert_blank(0), 3),
    (lambda d: d.delete_pages([0]), 1),
    (lambda d: d.move_page(2, 0), 0),
    (lambda d: d.reorder([2, 1, 0]), 0),
])
def test_selection_follows_its_markup_to_a_new_page_number(app, tmp_path, change, new_page):
    """Issue #60: a page change before the selected markup's page dropped the selection."""
    cv = make_canvas(tmp_path, pages=((612, 792),) * 3)
    cv.doc.add_rect(2, fitz.Rect(100, 100, 200, 200))
    cv.select(cv.doc.markups()[0])
    xref = cv.selected.xref
    change(cv.doc)
    cv.reload()
    assert cv.selected is not None and (cv.selected.xref, cv.selected.page_no) == (xref, new_page)


def move_mouse(cv, pos):
    """Send a mouse move, no button down, to viewport position pos. (QTest.mouseMove moves the real cursor, and an
    offscreen cursor that is already there sends nothing.)"""
    ev = QtGui.QMouseEvent(QtCore.QEvent.MouseMove, QtCore.QPointF(pos), QtCore.Qt.NoButton, QtCore.Qt.NoButton,
                           QtCore.Qt.NoModifier)
    QtWidgets.QApplication.sendEvent(cv.viewport(), ev)


def hover(cv, pno, pt):
    """Move the mouse over PDF point pt of page pno."""
    move_mouse(cv, cv.mapFromScene(cv._to_scene(pno, pt)))


def test_moving_the_mouse_over_a_page_reports_the_point_in_page_inches(app, tmp_path):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 2)
    seen = []
    cv.cursor_moved.connect(lambda p, x, y: seen.append((p, x, y)))
    cv.set_zoom(1.0)
    hover(cv, 0, (144, 72))
    p, x, y = seen[-1]
    assert p == 0 and x == pytest.approx(2.0, abs=0.05) and y == pytest.approx(1.0, abs=0.05)


def test_the_cursor_between_pages_or_off_the_view_reports_that_it_left(app, tmp_path):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 2)
    left = []
    cv.cursor_left.connect(lambda: left.append(1))
    cv.set_zoom(1.0)
    hover(cv, 0, (144, 72))
    assert not left
    move_mouse(cv, cv.mapFromScene(QtCore.QPointF(5, cv._rects[0].bottom() + 7)))    # in the gap
    assert left
    left.clear()
    QtWidgets.QApplication.sendEvent(cv.viewport(), QtCore.QEvent(QtCore.QEvent.Leave))
    assert left


def test_a_jump_to_another_page_can_be_undone_with_back_and_redone_with_forward(app, tmp_path):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 4)
    cv.set_zoom(1.0)
    cv.verticalScrollBar().setValue(120)
    start = cv.view()
    changes = []
    cv.history_changed.connect(lambda: changes.append(1))
    assert not cv.can_back and not cv.can_forward
    cv.goto_page(3)
    assert cv.can_back and not cv.can_forward and changes
    cv.back()
    assert cv.view() == start and cv.current_page() == 0
    assert cv.can_forward and not cv.can_back
    cv.forward()
    assert cv.current_page() == 3 and cv.can_back


def test_back_restores_the_zoom_the_reader_had(app, tmp_path):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 3)
    cv.set_zoom(2.0)
    cv.goto_page(2)
    cv.set_zoom(0.5)
    cv.back()
    assert cv.zoom == pytest.approx(2.0) and cv.current_page() == 0


def test_scrolling_and_zooming_alone_do_not_fill_the_history(app, tmp_path):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 3)
    cv.verticalScrollBar().setValue(300)
    cv.set_zoom(2.0)
    cv.fit_width()
    assert not cv.can_back


def test_following_a_page_link_is_a_jump(app, tmp_path):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 3)
    cv.set_zoom(1.0)
    cv.doc.add_link_goto(0, fitz.Rect(100, 100, 200, 150), 2)
    cv._follow_link(0, (150, 120))
    assert cv.current_page() == 2 and cv.can_back


# ---------- the current page and the history follow the document's pages ----------
def test_the_current_page_stays_inside_the_document_when_pages_go_away(app, tmp_path):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 3)
    cv.set_zoom(0.15)                                   # every page fits: scrolling never corrects the current page
    cv.goto_page(2)
    cv.doc.delete_pages([2])
    cv.reload()
    assert cv.current_page() == 1


def test_undoing_an_insert_keeps_the_current_page_inside_the_document(app, tmp_path):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 3)
    cv.set_zoom(0.15)
    cv.doc.insert_blank(3)
    cv.reload()
    cv.goto_page(3)
    assert cv.doc.undo()
    cv.reload()
    assert cv.current_page() == 2


def two_jumps(cv):
    cv.goto_page(1)
    cv.goto_page(2)
    assert cv.can_back


@pytest.mark.parametrize("change", [
    lambda d: d.insert_blank(0),
    lambda d: d.delete_pages([0]),
    lambda d: d.rotate_pages([1], 90),
    lambda d: d.move_page(0, 2),                      # same-size pages swap places: no size changes, the order does
], ids=["insert", "delete", "rotate", "move"])
def test_a_structural_change_clears_the_view_history(app, tmp_path, change):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 4)
    cv.set_zoom(1.0)
    two_jumps(cv)
    seen = []
    cv.history_changed.connect(lambda: seen.append(1))
    change(cv.doc)
    cv.reload()
    assert not cv.can_back and not cv.can_forward and seen


def test_undoing_a_structural_change_clears_the_view_history(app, tmp_path):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 4)
    cv.set_zoom(1.0)
    cv.doc.insert_blank(0)
    cv.reload()
    two_jumps(cv)
    assert cv.doc.undo()
    cv.reload()
    assert not cv.can_back


def test_edits_that_keep_the_pages_keep_the_view_history(app, tmp_path):
    cv = make_canvas(tmp_path, pages=[(612, 792)] * 4)
    cv.set_zoom(1.0)
    two_jumps(cv)
    cv.doc.add_rect(0, fitz.Rect(50, 50, 150, 100))
    cv.reload()
    cv.doc.undo()
    cv.reload()
    cv.set_zoom(1.5)
    cv.doc.save(str(tmp_path / "saved.pdf"))
    cv.reload()
    assert cv.can_back


# ---------- page_at ----------
def page_at_by_scanning(cv, scene_pt):
    for i, r in enumerate(cv._rects):
        if r.adjusted(0, -14 / 2, 0, 14 / 2).contains(scene_pt):
            return i
    return None


def test_page_at_finds_the_page_or_none_for_every_point_of_a_mixed_size_document(app, tmp_path):
    sizes = [(612, 792), (1224, 792), (612, 792), (400, 300), (2592, 1728), (612, 792)]
    cv = make_canvas(tmp_path, pages=sizes)
    cv.set_zoom(0.5)
    bounds = cv.scene().sceneRect()
    ys = [bounds.top() - 20, bounds.bottom() + 20]
    for r in cv._rects:                               # every edge of every page, and the middle of every gap
        ys += [r.top() - 7, r.top() - 7.5, r.top() - 6.9, r.top(), r.top() + 1, r.bottom() - 1, r.bottom(),
               r.bottom() + 6.9, r.bottom() + 7, r.bottom() + 7.1]
    xs = [bounds.left() - 5, bounds.right() + 5] + [x for r in cv._rects for x in (r.left() - 1, r.left(), r.center().x(), r.right(), r.right() + 1)]
    for y in ys:
        for x in xs:
            pt = QtCore.QPointF(x, y)
            assert cv.page_at(pt) == page_at_by_scanning(cv, pt), (x, y)
    assert [cv.page_at(r.center()) for r in cv._rects] == list(range(len(sizes)))


# ---------- the preview of a multi-click tool ----------
@pytest.mark.parametrize("tool", ["Length", "Polyline", "Area"])
def test_the_dashed_preview_of_a_multi_click_tool_follows_the_pointer_between_clicks(app, tmp_path, tool):
    cv = make_canvas(tmp_path, pages=[(612, 792)])
    cv.set_zoom(1.0)
    cv.set_tool(tool)
    assert cv.viewport().hasMouseTracking() and not cv._overlay      # moves with no button down reach the canvas
    QtTest.QTest.mouseClick(cv.viewport(), QtCore.Qt.LeftButton, pos=cv.mapFromScene(cv._to_scene(0, (100, 100))))
    for target in [(200, 150), (260, 300)]:                       # no button down: the pointer is just moving
        hover(cv, 0, target)
        (item,) = cv._overlay
        end = item.path().elementAt(item.path().elementCount() - 1)
        want = cv._to_scene(0, target)
        assert (end.x, end.y) == pytest.approx((want.x(), want.y()), abs=1.0)
