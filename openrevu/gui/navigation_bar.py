"""The navigation bar under the workspace: pages, back and forward, zoom, and the page's size and scale."""
from __future__ import annotations

import re

from PyQt5 import QtCore, QtWidgets as W

from .. import theme
from ..canvas import PX_PER_PT, ZOOM_MAX_PCT, ZOOM_MIN_PCT, Canvas
from ..icons import tool_icon

ZOOMS = [25, 50, 75, 100, 125, 150, 200, 300, 400]
_POSITION = re.compile(r"\s*\(\s*\d+\s+of\s+\d+\s*\)\s*$")     # the "(2 of 9)" the page box shows after the label


def page_text(label: str, page: int, count: int) -> str:
    """What the page box shows: the page label (the number when the page has none) and the position."""
    return f"{label or page + 1} ({page + 1} of {count})"


def page_from_text(text: str, labels: list[str]) -> int | None:
    """The page (0-based) that typed text names, or None. A label wins over a number, so a sheet labelled 2 that is
    the third page is found by typing 2. The position the box shows after the label is ignored."""
    t = _POSITION.sub("", text).strip()
    for i, label in enumerate(labels):
        if label and label.casefold() == t.casefold():
            return i
    if t.isdigit() and 1 <= int(t) <= len(labels):
        return int(t) - 1
    return None


class _RightEnd(W.QWidget):
    """The labels at the right end of the bar. They get only the room the controls leave, and drop out from the first
    rather than be clipped or pushed over the controls."""

    def __init__(self, labels: list[W.QLabel]):
        super().__init__()
        self.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Preferred)   # adds nothing to the bar's minimum
        self.labels = labels
        row = W.QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addStretch(1)
        for lbl in labels:
            lbl.setProperty("role", "muted")
            lbl.setContentsMargins(6, 0, 6, 0)
            row.addWidget(lbl)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.fit()

    def fit(self):
        widths = [lbl.sizeHint().width() for lbl in self.labels]
        for i, lbl in enumerate(self.labels):
            lbl.setVisible(sum(widths[i:]) <= self.width())


class NavigationBar(W.QWidget):
    """Shows one canvas at a time (show_canvas) and drives it. The window calls show_canvas again whenever the canvas
    or its document reports a change."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("navigationBar")
        self.setAttribute(QtCore.Qt.WA_StyledBackground)
        self.setSizePolicy(W.QSizePolicy.Preferred, W.QSizePolicy.Fixed)  # never narrower than its controls
        self.canvas: Canvas | None = None
        row = W.QHBoxLayout(self)
        row.setContentsMargins(4, 2, 4, 2)
        row.setSpacing(2)
        self.first_btn = self._button(row, "page-first", "First page (Ctrl+Home)", lambda c: c.goto_page(0))
        self.prev_btn = self._button(row, "page-up", "Previous page (PgUp)", lambda c: c.goto_page(c.current_page() - 1))
        self.page_box = W.QLineEdit()
        self.page_box.setMinimumWidth(110)       # `A-101 (12 of 40)` still fits; it gives way before anything overlaps
        self.page_box.setMaximumWidth(170)
        self.page_box.setToolTip("Page label and position. Type a page label or number and press Enter.")
        self.page_box.returnPressed.connect(self._go_to_typed_page)
        self.page_box.editingFinished.connect(self._reset_page_box)     # leaving the box undoes an edit that was not entered
        row.addWidget(self.page_box)
        self.next_btn = self._button(row, "page-down", "Next page (PgDown)", lambda c: c.goto_page(c.current_page() + 1))
        self.last_btn = self._button(row, "page-last", "Last page (Ctrl+End)", lambda c: c.goto_page(c.doc.page_count - 1))
        row.addSpacing(8)
        self.back_btn = self._button(row, "back", "Back to the previous view (Alt+Left)", Canvas.back)
        self.forward_btn = self._button(row, "forward", "Forward to the next view (Alt+Right)", Canvas.forward)
        row.addSpacing(8)
        self.zoom_out_btn = self._button(row, "zoom-out", "Zoom out (Ctrl+-)", lambda c: c.set_zoom(c.zoom / 1.25))
        self.zoom_box = W.QComboBox(editable=True)
        self.zoom_box.setFixedWidth(84)
        self.zoom_box.addItems([f"{z}%" for z in ZOOMS])
        self.zoom_box.setCurrentText("100%")
        self.zoom_box.activated.connect(lambda _i: self.zoom_from_box())
        self.zoom_box.lineEdit().editingFinished.connect(self.zoom_from_box)
        row.addWidget(self.zoom_box)
        self.zoom_in_btn = self._button(row, "zoom-in", "Zoom in (Ctrl+=)", lambda c: c.set_zoom(c.zoom * 1.25))
        self.fit_width_btn = self._button(row, "fit-width", "Fit width (Ctrl+0)", Canvas.fit_width)
        self.fit_page_btn = self._button(row, "fit-page", "Fit page (Ctrl+9)", Canvas.fit_page)
        self.size_lbl = W.QLabel()
        self.size_lbl.setToolTip("Page size")
        self.scale_lbl = W.QLabel()
        self.scale_lbl.setToolTip("Scale of this page")
        self.info = _RightEnd([self.size_lbl, self.scale_lbl])       # the scale also shows in the status bar
        row.addWidget(self.info)
        self.show_canvas(None)

    def _button(self, row, icon, tip, act) -> W.QToolButton:
        b = W.QToolButton()
        b.setIcon(tool_icon(icon))
        b.setIconSize(QtCore.QSize(theme.ICON_PX, theme.ICON_PX))
        b.setToolTip(tip)
        b.clicked.connect(lambda _=False: self.canvas and act(self.canvas))
        row.addWidget(b)
        return b

    def show_canvas(self, cv: Canvas | None):
        """Show the state of `cv` (the current document's canvas), or an empty disabled bar for None."""
        self.canvas = cv
        self.setEnabled(cv is not None)
        if cv is None:
            self.page_box.clear()
            self.size_lbl.clear()
            self.scale_lbl.clear()
            self.back_btn.setEnabled(False)
            self.forward_btn.setEnabled(False)
            return
        self.back_btn.setEnabled(cv.can_back)
        self.forward_btn.setEnabled(cv.can_forward)
        if not self._typing():
            self._reset_page_box()
        self._show_zoom()
        d, p = cv.doc, cv.current_page()
        rect = d.doc[p].rect
        self.size_lbl.setText(f"{rect.width / 72:.2f} x {rect.height / 72:.2f} in")
        self.scale_lbl.setText(d.scale_label(p))
        self.info.fit()                     # the text widths changed

    def _typing(self) -> bool:
        """The user has the page box and has changed its text, which a refresh must not overwrite."""
        return self.page_box.hasFocus() and self.page_box.isModified()

    def _reset_page_box(self):
        cv = self.canvas
        if cv is None:
            return
        p = cv.current_page()
        self.page_box.setText(page_text(cv.doc.page_label(p), p, cv.doc.page_count))

    def _show_zoom(self):
        self.zoom_box.blockSignals(True)
        self.zoom_box.setCurrentText(f"{round(self.canvas.zoom / PX_PER_PT * 100)}%")
        self.zoom_box.blockSignals(False)

    def _go_to_typed_page(self):
        cv = self.canvas
        if cv is None:
            return
        n = cv.doc.page_count
        page = page_from_text(self.page_box.text(), [cv.doc.page_label(i) for i in range(n)])
        if page is not None:
            cv.goto_page(page)
        self._reset_page_box()

    def zoom_from_box(self):
        if self.canvas is None:
            return
        try:
            pct = float(self.zoom_box.currentText().strip().rstrip("%"))
        except ValueError:
            return self._show_zoom()
        self.canvas.set_zoom(max(ZOOM_MIN_PCT, min(ZOOM_MAX_PCT, pct)) / 100 * PX_PER_PT)
