"""The navigation bar: page box, page and zoom buttons, back and forward, page size and scale."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import fitz
import pytest

pytest.importorskip("PyQt5")
from PyQt5 import QtCore, QtTest, QtWidgets

from openrevu.canvas import PX_PER_PT, Canvas
from openrevu.core import Document, Scale
from openrevu.gui.navigation_bar import NavigationBar, page_from_text, page_text


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def bar(app, tmp_path):
    """A navigation bar on a four-page document with labels A-101 .. A-104 on a 17 x 11 in sheet size."""
    d = fitz.open()
    for _ in range(4):
        d.new_page(width=1224, height=792)
    d.set_page_labels([{"startpage": 0, "prefix": "A-", "style": "D", "firstpagenum": 101}])
    path = tmp_path / "plan.pdf"; d.save(path)
    cv = Canvas(Document(str(path)))
    cv.resize(1000, 700); cv.show()
    b = NavigationBar()
    b.show_canvas(cv)
    app.processEvents()
    return b


def refresh(b):
    """What the window does when the canvas reports a change."""
    b.show_canvas(b.canvas)


def type_into_page_box(b, text):
    b.page_box.setText(text)
    b.page_box.returnPressed.emit()


def test_the_page_box_shows_the_label_and_the_position(bar):
    assert bar.page_box.text() == "A-101 (1 of 4)"
    bar.canvas.goto_page(2); refresh(bar)
    assert bar.page_box.text() == "A-103 (3 of 4)"


def test_a_page_without_a_label_shows_its_number(app, tmp_path):
    d = fitz.open(); d.new_page(); d.new_page(); path = tmp_path / "p.pdf"; d.save(path)
    b = NavigationBar(); b.show_canvas(Canvas(Document(str(path))))
    assert b.page_box.text() == "1 (1 of 2)"


def test_a_typed_label_goes_to_that_page(bar):
    type_into_page_box(bar, "a-103")
    assert bar.canvas.current_page() == 2


def test_a_typed_number_goes_to_that_page(bar):
    type_into_page_box(bar, "4")
    assert bar.canvas.current_page() == 3


def test_the_box_text_can_be_edited_in_place(bar):
    type_into_page_box(bar, "A-102 (1 of 4)")        # the label changed, the old suffix was left behind
    assert bar.canvas.current_page() == 1


@pytest.mark.parametrize("typed", ["", "nope", "0", "5", "A-105"])
def test_text_that_names_no_page_changes_nothing_and_restores_the_box(bar, typed):
    type_into_page_box(bar, typed)
    assert bar.canvas.current_page() == 0 and bar.page_box.text() == "A-101 (1 of 4)"


def test_page_from_text_prefers_a_label_over_a_number():
    assert page_from_text("2", ["1", "2", "3"]) == 1
    assert page_from_text("2", ["x", "y", "2"]) == 2        # the label "2" is page 3
    assert page_from_text("  B  ", ["A", "B"]) == 1
    assert page_from_text("B (2 of 2)", ["A", "B"]) == 1
    assert page_from_text("7", ["A", "B"]) is None


def test_page_text_falls_back_to_the_number():
    assert page_text("A-101", 0, 3) == "A-101 (1 of 3)"
    assert page_text("", 1, 3) == "2 (2 of 3)"


def test_page_buttons_move_by_page_and_to_the_ends(bar):
    bar.last_btn.click(); assert bar.canvas.current_page() == 3
    bar.prev_btn.click(); assert bar.canvas.current_page() == 2
    bar.first_btn.click(); assert bar.canvas.current_page() == 0
    bar.next_btn.click(); assert bar.canvas.current_page() == 1


def test_back_and_forward_follow_the_jumps(bar):
    assert not bar.back_btn.isEnabled() and not bar.forward_btn.isEnabled()
    bar.last_btn.click(); refresh(bar)
    assert bar.back_btn.isEnabled() and not bar.forward_btn.isEnabled()
    bar.back_btn.click(); refresh(bar)
    assert bar.canvas.current_page() == 0 and bar.page_box.text() == "A-101 (1 of 4)"
    assert bar.forward_btn.isEnabled() and not bar.back_btn.isEnabled()
    bar.forward_btn.click()
    assert bar.canvas.current_page() == 3


def test_zoom_buttons_and_box(bar):
    bar.canvas.set_zoom(2 * PX_PER_PT); refresh(bar)
    assert bar.zoom_box.currentText() == "200%"
    bar.zoom_out_btn.click()
    assert bar.canvas.zoom == pytest.approx(2 * PX_PER_PT / 1.25)
    bar.zoom_in_btn.click(); bar.zoom_in_btn.click()
    assert bar.canvas.zoom == pytest.approx(2 * PX_PER_PT * 1.25)
    bar.zoom_box.setCurrentText("50%"); bar.zoom_from_box()
    assert bar.canvas.zoom == pytest.approx(0.5 * PX_PER_PT)
    bar.fit_page_btn.click()
    assert bar.canvas.zoom != pytest.approx(0.5 * PX_PER_PT)


@pytest.mark.parametrize("typed, shown", [("800", "800%"), ("5000", "800%"), ("10", "10%"), ("1", "10%")])
def test_zoom_box_limits_match_the_canvas(bar, typed, shown):
    """Issue #26: the canvas stopped at 600% and 15% while the zoom box offered 800% and 10%."""
    bar.zoom_box.setCurrentText(typed); bar.zoom_from_box()
    refresh(bar)
    assert bar.zoom_box.currentText() == shown


def test_nonsense_in_the_zoom_box_brings_the_old_value_back(bar):
    bar.canvas.set_zoom(PX_PER_PT); refresh(bar)
    bar.zoom_box.setCurrentText("junk"); bar.zoom_from_box()
    assert bar.zoom_box.currentText() == "100%"


def test_the_right_end_shows_the_page_size_and_the_scale(bar):
    assert bar.size_lbl.text() == "17.00 x 11.00 in"
    assert bar.scale_lbl.text() == "not set"
    bar.canvas.doc.set_scale(Scale.from_ratio(0.25, 1, "ft"), page=1)
    bar.canvas.goto_page(1); refresh(bar)
    assert bar.scale_lbl.text() == "1 in = 4'-0\""


def test_with_no_document_the_bar_is_empty_and_disabled(bar):
    bar.show_canvas(None)
    assert bar.page_box.text() == "" and bar.size_lbl.text() == "" and bar.scale_lbl.text() == ""
    assert not bar.isEnabled()


def focus_page_box(app, b):
    b.show()
    b.activateWindow()
    assert QtTest.QTest.qWaitForWindowActive(b)
    b.page_box.setFocus()
    app.processEvents()
    assert b.page_box.hasFocus()


def start_typing(app, b, text):
    """Focus the page box and type text into it, as a user does."""
    focus_page_box(app, b)
    b.page_box.selectAll()
    QtTest.QTest.keyClicks(b.page_box, text)
    app.processEvents()
    assert b.page_box.hasFocus() and b.page_box.text() == text


def test_a_refresh_does_not_overwrite_what_the_user_is_typing_in_the_page_box(app, bar):
    start_typing(app, bar, "A-10")
    bar.canvas.goto_page(2)                              # the canvas reports a page change while the box is being edited
    refresh(bar)
    assert bar.page_box.text() == "A-10"


def test_entering_a_page_in_the_box_shows_its_label_and_position_again(app, bar):
    start_typing(app, bar, "a-103")
    QtTest.QTest.keyClick(bar.page_box, QtCore.Qt.Key_Return)
    refresh(bar)
    assert bar.canvas.current_page() == 2 and bar.page_box.text() == "A-103 (3 of 4)"


def test_leaving_the_box_after_an_edit_that_was_not_entered_restores_it(app, bar):
    start_typing(app, bar, "A-10")
    bar.zoom_box.setFocus()
    app.processEvents()
    assert bar.page_box.text() == "A-101 (1 of 4)"


def test_the_box_follows_the_page_while_it_has_focus_but_is_not_being_edited(app, bar):
    focus_page_box(app, bar)
    bar.canvas.goto_page(3)
    refresh(bar)
    assert bar.page_box.text() == "A-104 (4 of 4)"


def test_a_narrow_bar_drops_the_page_size_then_the_scale_and_never_overlaps(bar, app):
    """A narrow centre (wide side panels) gives the bar less room than it asks for. The labels at the right end go
    first, page size before scale (the status bar shows the scale too), so no two controls draw over each other."""
    host = QtWidgets.QWidget()                   # in the window the bar is a child, so its layout cannot widen it
    QtWidgets.QVBoxLayout(host).addWidget(bar)
    host.layout().setContentsMargins(0, 0, 0, 0)
    host.show()
    seen = []
    for width in range(1100, bar.minimumSizeHint().width() - 1, -10):     # the bar is never narrower than its controls
        host.resize(width, bar.sizeHint().height())
        app.processEvents()
        assert bar.width() == width
        seen.append((bar.size_lbl.isVisible(), bar.scale_lbl.isVisible()))
        shown = sorted((w for w in bar.findChildren(QtWidgets.QWidget) if w.isVisible() and w.parent() is bar),
                       key=lambda w: w.x())
        for left, right in zip(shown, shown[1:]):
            assert left.geometry().right() < right.x(), (width, left, right)
    assert seen[0] == (True, True) and seen[-1] == (False, False)
    assert (False, True) in seen and (True, False) not in seen      # the size goes first
