"""Continuous-scroll PDF canvas with markup tools, selection, move and resize."""
from __future__ import annotations

import bisect
import itertools
import math

import pymupdf as fitz  # PyMuPDF
from PyQt5 import QtCore, QtGui, QtWidgets as W

from . import theme
from .core import UNITS, Document, Markup, Scale
from .view_history import View, ViewHistory

GAP = 14
DRAG_TOOLS = {"Rectangle", "Ellipse", "Line", "Arrow", "Cloud", "Highlight", "Underline", "Strikeout",
              "Squiggly", "Calibrate", "Text", "Callout", "Redact", "RectArea", "EllipseArea", "Diameter",
              "Stamp", "Signature", "Viewport", "Snapshot", "Image", "Link", "CopyText"}
POLY_TOOLS = {"Length", "Area", "Perimeter", "Volume", "Polyline"}
ANGLE_TOOLS = {"Angle"}
ALL_TOOLS = ["Select", "Rectangle", "Ellipse", "Line", "Arrow", "Polyline", "Cloud", "Pen", "Highlight",
             "Underline", "Strikeout", "Squiggly", "Text", "Callout", "Note", "Stamp", "Signature", "Redact",
             "Calibrate", "Length", "Polyline", "Perimeter", "Area", "RectArea", "EllipseArea", "Volume",
             "Diameter", "Angle", "Count"]
HANDLE = 8
# Pages are rendered whole up to FULL_PAGE_PX pixels. A bigger page gets a backdrop of about BACKDROP_PX pixels,
# with the visible region, plus DETAIL_MARGIN of the viewport size on each side, rendered on top at full resolution.
FULL_PAGE_PX = 8_000_000
BACKDROP_PX = 2_000_000
DETAIL_MARGIN = 0.25
# Zoom is in screen pixels per PDF point; the user sees it as a percentage, where 100% is 96 dpi.
PX_PER_PT = 96 / 72
ZOOM_MIN_PCT, ZOOM_MAX_PCT = 10, 800
ZOOM_MIN, ZOOM_MAX = ZOOM_MIN_PCT / 100 * PX_PER_PT, ZOOM_MAX_PCT / 100 * PX_PER_PT
ZOOM_SETTLE_MS = 150   # wheel zoom scales the current picture at once and re-renders after this pause
# tools that need a region with both a width and a height (a straight horizontal or vertical drag has no area)
AREA_TOOLS = {"Rectangle", "Ellipse", "Cloud", "Highlight", "Underline", "Strikeout", "Squiggly", "Text", "Callout",
              "Redact", "RectArea", "EllipseArea", "Viewport", "Snapshot", "CopyText", "Link", "Image", "Stamp", "Signature"}


class Canvas(W.QGraphicsView):
    status = QtCore.pyqtSignal(str)
    changed = QtCore.pyqtSignal()          # document content changed
    selection_changed = QtCore.pyqtSignal()
    page_changed = QtCore.pyqtSignal(int)
    zoom_changed = QtCore.pyqtSignal(float)
    tool_done = QtCore.pyqtSignal()  # a markup was placed with the current tool
    context_requested = QtCore.pyqtSignal(object, QtCore.QPoint, int, tuple)  # markup|None, global pos, page, pdf point
    cursor_moved = QtCore.pyqtSignal(int, float, float)   # the mouse is over this page, at (x, y) inches from its top left
    cursor_left = QtCore.pyqtSignal()                     # the mouse is no longer over a page
    history_changed = QtCore.pyqtSignal()                 # can_back or can_forward may have changed

    def __init__(self, doc: Document):
        super().__init__()
        self.setScene(W.QGraphicsScene(self))
        self.apply_theme()
        self.setAlignment(QtCore.Qt.AlignHCenter | QtCore.Qt.AlignTop)
        self.setRenderHint(QtGui.QPainter.SmoothPixmapTransform)
        self.doc = doc
        self.zoom, self.tool = 1.25, "Select"
        self.color = (1.0, 0.0, 0.0)
        self.width, self.opacity = 1.5, 1.0
        self.fill = None  # fill colour for new rectangles/ellipses; None = no fill
        self.stamp_text, self.count_group, self.depth = "APPROVED", "Count", 1.0
        self.selected: Markup | None = None
        self.tool_chest_item = None  # callable(pno, pt) when placing a tool chest item
        self._rects: list[QtCore.QRectF] = []
        self._page_ends: list[float] = []     # each page's bottom plus half a gap, for page_at
        self._pix: dict[int, W.QGraphicsPixmapItem] = {}      # whole page, or a low-resolution backdrop
        self._detail: dict[int, W.QGraphicsPixmapItem] = {}   # full-resolution visible part of a backdrop page
        self._overlay: list = []
        self._hits: list = []
        self._hit_items: list = []
        self._pg = None
        self._start = None
        self._pts: list = []
        self._mode = None   # 'move' | 'resize' | 'pan' | None
        self._last = None
        self._cur_page = 0
        self.history = ViewHistory()
        self._structure = None     # what the pages were at the last layout (see relayout)
        self._hold_render = False  # while True, render_visible does nothing (a zoom is in progress)
        self._wheel_zoom = None    # (zoom, viewport position) of a wheel zoom waiting to settle
        self._settle_timer = QtCore.QTimer(self, singleShot=True, interval=ZOOM_SETTLE_MS)
        self._settle_timer.timeout.connect(self._settle_wheel_zoom)
        self.viewport().setMouseTracking(True)    # cursor_moved needs moves with no button down
        self.verticalScrollBar().valueChanged.connect(self._on_scroll)
        self.horizontalScrollBar().valueChanged.connect(self.render_visible)
        self.relayout()
        self.set_tool("Select")

    def apply_theme(self):
        self.setBackgroundBrush(QtGui.QColor(theme.current().canvas))

    def changeEvent(self, ev):
        super().changeEvent(ev)
        if ev.type() == QtCore.QEvent.StyleChange:      # app.setStyleSheet sends this to every widget on a theme switch
            self.apply_theme()

    def set_tool(self, name: str):
        self.tool = name
        self._reset()
        self.tool_chest_item = None
        shapes = {"Select": QtCore.Qt.ArrowCursor, "Pan": QtCore.Qt.OpenHandCursor, "Note": QtCore.Qt.PointingHandCursor}
        self.viewport().setCursor(shapes.get(name, QtCore.Qt.CrossCursor))

    # ---------- layout & rendering ----------
    def relayout(self):
        if self._wheel_zoom:                              # finish the wheel zoom; it lays out anyway
            return self._settle_wheel_zoom()
        self.scene().clear()
        self._pix.clear()
        self._detail.clear()
        self._overlay.clear()
        self._hit_items.clear()
        self._rects = []
        structure = []
        y, maxw = GAP, 0
        for p in self.doc.doc:
            rect = p.rect
            w, h = rect.width * self.zoom, rect.height * self.zoom
            self._rects.append(QtCore.QRectF(0, y, w, h))
            structure.append((p.xref, p.rotation, rect.width, rect.height))
            y += h + GAP
            maxw = max(maxw, w)
        self._page_ends = [r.bottom() + GAP / 2 for r in self._rects]
        # Pages were added, removed, moved or turned: page numbers in the view history now name other pages, and the
        # current page may be past the end (scrolling would have corrected it, but a document that fits does not scroll).
        self._cur_page = max(0, min(self._cur_page, len(self._rects) - 1))
        changed = self._structure is not None and structure != self._structure
        self._structure = structure
        if changed:
            self.history = ViewHistory()
            self.history_changed.emit()
        for i, r in enumerate(self._rects):
            r.moveLeft((maxw - r.width()) / 2)
            self.scene().addRect(r, QtGui.QPen(QtCore.Qt.NoPen), QtGui.QBrush(QtCore.Qt.white)).setZValue(0)
        self.scene().setSceneRect(-GAP, 0, maxw + 2 * GAP, y)
        self.render_visible()
        self._draw_selection()
        self._draw_hits()

    def _visible_pages(self, view, margin=1.0):
        pad = view.height() * margin
        top, bot = view.top() - pad, view.bottom() + pad
        return [i for i, r in enumerate(self._rects) if r.bottom() >= top and r.top() <= bot]

    def render_visible(self):
        if self._hold_render:
            return
        view = self.mapToScene(self.viewport().rect()).boundingRect()
        want = set(self._visible_pages(view))
        for i in list(self._pix):
            if i not in want:
                self._drop(i)
        for i in want:
            if i not in self._pix:
                self._render_page(i)
            if self._full_px(i) > FULL_PAGE_PX:
                self._render_detail(i, view)

    def _dpr(self):
        return max(1.0, self.devicePixelRatioF())     # on a high-DPI screen render more pixels, so the page is sharp

    def _full_px(self, i):
        """Pixels page i needs when rendered whole at full resolution."""
        r = self._rects[i]
        return r.width() * r.height() * self._dpr() ** 2

    def _render_page(self, i):
        """Render page i whole, or, when that would need too many pixels, as a low-resolution backdrop
        that _render_detail covers with the visible part at full resolution."""
        scale = self.zoom * self._dpr()
        px = self._full_px(i)
        if px > FULL_PAGE_PX:
            scale *= math.sqrt(BACKDROP_PX / px)
        self._pix[i] = self._add_pixmap(i, scale, 1)

    def _render_detail(self, i, view):
        """Cover the visible part of page i (plus a margin) with a full-resolution pixmap, unless one already does."""
        page = self._rects[i]
        seen = view.intersected(page)
        old = self._detail.get(i)
        if seen.isEmpty() or (old is not None and old.sceneBoundingRect().adjusted(-1, -1, 1, 1).contains(seen)):
            return
        if old is not None:
            self.scene().removeItem(old)
        mx, my = view.width() * DETAIL_MARGIN, view.height() * DETAIL_MARGIN
        area = view.adjusted(-mx, -my, mx, my).intersected(page).translated(-page.topLeft())
        z = self.zoom
        clip = fitz.Rect(area.left() / z, area.top() / z, area.right() / z, area.bottom() / z)
        self._detail[i] = self._add_pixmap(i, z * self._dpr(), 2, clip)

    def _add_pixmap(self, i, scale, z_value, clip=None):
        pix = self.doc.render(i, scale, clip)
        img = QtGui.QImage(pix.samples_mv, pix.width, pix.height, pix.stride, QtGui.QImage.Format_RGB888)
        qpix = QtGui.QPixmap.fromImage(img.copy())
        ratio = scale / self.zoom                         # pixels per scene unit, so the logical size matches the layout
        qpix.setDevicePixelRatio(ratio)
        item = self.scene().addPixmap(qpix)
        item.setPos(self._rects[i].topLeft() + QtCore.QPointF(pix.x, pix.y) / ratio)
        item.setZValue(z_value)
        return item

    def _drop(self, i):
        for items in (self._pix, self._detail):
            if i in items:
                self.scene().removeItem(items.pop(i))

    def invalidate(self, pages=None):
        """Re-render pages (all if None) after an edit."""
        if self._wheel_zoom:                              # the settled zoom renders every page afresh
            return self._settle_wheel_zoom()
        for i in list(self._pix) if pages is None else pages:
            self._drop(i)
        self.render_visible()
        self._draw_selection()

    def reload(self):
        """Layout changed (pages added/removed/rotated/zoomed)."""
        if self.selected is not None:
            old = self.selected
            self.selected = None
            try:
                self.selected = self._refind(old)
            except RuntimeError:  # stale object: fall back to xref identity captured earlier
                pass
            self.selection_changed.emit()
        self.relayout()

    def _on_scroll(self):
        self.render_visible()
        c = self.mapToScene(self.viewport().rect().center())
        for i, r in enumerate(self._rects):
            if r.top() - GAP / 2 <= c.y() <= r.bottom() + GAP / 2:
                if i != self._cur_page:
                    self._cur_page = i
                    self.page_changed.emit(i)
                break

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.render_visible()

    def goto_page(self, i, y_offset=0.0):
        """Scroll to page i. This is the one way every jump goes (page buttons, bookmarks, search hits, links,
        thumbnails, the Markups List), so it is where a jump is recorded for back and forward."""
        origin = self.view()
        i = max(0, min(len(self._rects) - 1, i))
        self.verticalScrollBar().setValue(int(self._rects[i].top() - GAP + y_offset * self.zoom))
        self._cur_page = i
        self.render_visible()
        self.history.jump(origin, self.view())
        self.history_changed.emit()
        self.page_changed.emit(i)

    def view(self) -> View:
        return View(self._cur_page, self.zoom, (self.horizontalScrollBar().value(), self.verticalScrollBar().value()))

    def _show_view(self, v: View):
        if v.zoom != self.zoom:
            self.set_zoom(v.zoom)
        self.horizontalScrollBar().setValue(v.scroll[0])
        self.verticalScrollBar().setValue(v.scroll[1])
        self._cur_page = max(0, min(len(self._rects) - 1, v.page))
        self.render_visible()
        self.history_changed.emit()
        self.page_changed.emit(self._cur_page)

    @property
    def can_back(self) -> bool:
        return self.history.can_back

    @property
    def can_forward(self) -> bool:
        return self.history.can_forward

    def back(self):
        v = self.history.back(self.view())
        if v:
            self._show_view(v)

    def forward(self):
        v = self.history.forward(self.view())
        if v:
            self._show_view(v)

    def current_page(self) -> int:
        return self._cur_page

    def set_zoom(self, z, anchor: QtCore.QPoint | None = None):
        """Zoom to z, keeping the document point under `anchor` (a viewport position; default: the
        viewport centre) where it is on screen."""
        pos = self.viewport().rect().center() if anchor is None else anchor
        self._zoom_to(z, pos, self._doc_point(pos))

    def _zoom_to(self, z, pos, keep):
        """Zoom to z, then scroll so `keep` (page, PDF point) is at viewport position pos. Renders once."""
        z = max(ZOOM_MIN, min(ZOOM_MAX, z))
        self._settle_timer.stop()
        self._wheel_zoom = None
        self._hold_render = True                          # render once, at the final scroll position
        try:
            self.resetTransform()
            self.zoom = z
            self.relayout()
            if keep is not None:
                self._put_under(pos, *keep)
        finally:
            self._hold_render = False
        self._on_scroll()
        self.zoom_changed.emit(z)

    def _doc_point(self, pos):
        """(page, PDF point) shown at viewport position pos; outside the pages, relative to the nearest one."""
        if not self._rects:
            return None
        sp = self.mapToScene(pos)
        pno = self.page_at(sp)
        if pno is None:
            pno = min(range(len(self._rects)), key=lambda i: abs(self._rects[i].center().y() - sp.y()))
        return pno, self._to_pdf(pno, sp)

    def _put_under(self, pos, pno, pt):
        """Scroll so PDF point pt of page pno is at viewport position pos (as near as the scroll range allows)."""
        at = self.viewportTransform().map(self._to_scene(pno, pt))
        for bar, d in ((self.horizontalScrollBar(), at.x() - pos.x()), (self.verticalScrollBar(), at.y() - pos.y())):
            bar.setValue(bar.value() + round(d))

    def fit_page(self):
        if self.doc.page_count:
            pg = self.doc.doc[self._cur_page].rect
            vp = self.viewport()
            z = min((vp.width() - 2 * GAP) / pg.width, (vp.height() - 2 * GAP) / pg.height)
            self._zoom_to(z, QtCore.QPoint(vp.width() // 2, GAP), (self._cur_page, (pg.width / 2, 0)))   # page top at the top

    def fit_width(self):
        if self.doc.page_count:
            w = max(p.rect.width for p in self.doc.doc)
            self.set_zoom((self.viewport().width() - 2 * GAP) / w)

    # ---------- coordinates ----------
    def page_at(self, scene_pt):
        """The page whose rectangle, widened by half a gap above and below, holds scene_pt, or None. Pages run top to
        bottom, so the first page that ends below the point is the candidate. Exactly on the line between two pages
        both reach the point, and the next page may be the wider one, so that one is tried too."""
        i = bisect.bisect_left(self._page_ends, scene_pt.y())
        for j in (i, i + 1):
            if j < len(self._rects):
                r = self._rects[j]
                if r.top() - GAP / 2 <= scene_pt.y() and r.left() <= scene_pt.x() <= r.right():
                    return j
        return None

    def _to_pdf(self, pno, scene_pt):
        r = self._rects[pno]
        return ((scene_pt.x() - r.left()) / self.zoom, (scene_pt.y() - r.top()) / self.zoom)

    def _to_scene(self, pno, pt):
        r = self._rects[pno]
        return QtCore.QPointF(r.left() + pt[0] * self.zoom, r.top() + pt[1] * self.zoom)

    def _srect(self, pno, rect):
        return QtCore.QRectF(self._to_scene(pno, (rect[0], rect[1])), self._to_scene(pno, (rect[2], rect[3]))).normalized()

    # ---------- overlays ----------
    def _clear_overlay(self):
        for it in self._overlay:
            if it.scene():
                self.scene().removeItem(it)
        self._overlay.clear()

    def _draw_selection(self):
        self._clear_overlay()
        m = self.selected
        if not m:
            return
        try:
            r = self._srect(m.page_no, m.rect).adjusted(-3, -3, 3, 3)
        except Exception:
            self.selected = None
            return
        pen = QtGui.QPen(QtGui.QColor(0, 120, 255), 1, QtCore.Qt.DashLine)
        box = self.scene().addRect(r, pen)
        h = self.scene().addRect(QtCore.QRectF(r.right() - HANDLE / 2, r.bottom() - HANDLE / 2, HANDLE, HANDLE),
                                 QtGui.QPen(QtGui.QColor(0, 120, 255)), QtGui.QBrush(QtCore.Qt.white))
        for it in (box, h):
            it.setZValue(10)
            self._overlay.append(it)

    def set_hits(self, hits):
        self._hits = hits
        self._draw_hits()

    def _draw_hits(self):
        for it in self._hit_items:
            if it.scene():
                self.scene().removeItem(it)
        self._hit_items = []
        for pno, rect in self._hits:
            if pno < len(self._rects):
                it = self.scene().addRect(self._srect(pno, rect), QtGui.QPen(QtCore.Qt.NoPen),
                                          QtGui.QBrush(QtGui.QColor(255, 200, 0, 110)))
                it.setZValue(5)
                self._hit_items.append(it)

    def select(self, m: Markup | None):
        self.selected = m
        self._draw_selection()
        self.selection_changed.emit()

    # ---------- mouse ----------
    def mousePressEvent(self, ev):
        sp = self.mapToScene(ev.pos())
        if ev.button() == QtCore.Qt.MiddleButton:
            self._mode, self._last = "pan", ev.pos()
            return
        if ev.button() != QtCore.Qt.LeftButton:
            return super().mousePressEvent(ev)
        pno = self.page_at(sp)
        if self.tool == "Pan":
            self._mode, self._last = "pan", ev.pos()
            self._click = (ev.pos(), pno, self._to_pdf(pno, sp) if pno is not None else None)
            self.viewport().setCursor(QtCore.Qt.ClosedHandCursor)
            return
        if pno is None:
            return
        pt = self._to_pdf(pno, sp)
        if self.tool_chest_item:
            self.tool_chest_item(pno, pt)
            return
        t = self.tool
        if t == "Select":
            return self._press_select(ev, pno, pt, sp)
        if self._pg is not None and self._pg != pno and (self._pts or self._start):
            return  # multi-click tools stay on one page
        self._pg = pno
        if t in DRAG_TOOLS or t == "Pen":
            self._start, self._pts = pt, [pt]
        elif t in POLY_TOOLS or t in ANGLE_TOOLS:
            self._pts.append(pt)
            if t in ANGLE_TOOLS and len(self._pts) == 3:
                self._finish_angle()
            else:
                self._preview()
        elif t == "Count":
            self.doc.add_count(pno, pt, group=self.count_group or "Count")
            self._done([pno])
        elif t == "Fill":
            try:
                _, v = self.doc.add_fill_area(pno, pt)
                self.status.emit(f"Fill area: {v:.3f} {self.doc.scale_at(pno, [pt]).unit}²")
            except (ValueError, RuntimeError) as e:
                self.status.emit(str(e))
                return  # a missed click does not end the tool
            self._done([pno])
        elif t == "Note":
            text, ok = W.QInputDialog.getText(self, "Note", "Text:")
            if ok:
                self.doc.add_note(pno, pt, text)
                self._done([pno])

    def _press_select(self, ev, pno, pt, sp):
        if self.selected and self.selected.page_no == pno:
            hr = self._srect(pno, self.selected.rect).adjusted(-3, -3, 3, 3)
            if QtCore.QRectF(hr.right() - HANDLE, hr.bottom() - HANDLE, 2 * HANDLE, 2 * HANDLE).contains(sp):
                self._mode, self._start, self._pg = "resize", pt, pno
                return
        hit = self.doc.markup_at(pno, pt, tol=4 / self.zoom)
        self.select(hit)
        if hit:
            self._mode, self._start, self._pg = "move", pt, pno
        else:
            self._mode, self._last = "pan", ev.pos()
            self._click = (ev.pos(), pno, pt)

    def _report_cursor(self, pos):
        sp = self.mapToScene(pos)
        pno = self.page_at(sp)
        if pno is None or not self._rects[pno].contains(sp):
            return self.cursor_left.emit()
        x, y = self._to_pdf(pno, sp)
        self.cursor_moved.emit(pno, x / 72, y / 72)

    def viewportEvent(self, ev):
        if ev.type() == QtCore.QEvent.Leave:
            self.cursor_left.emit()
        return super().viewportEvent(ev)

    def mouseMoveEvent(self, ev):
        self._report_cursor(ev.pos())
        if self._mode == "pan":
            d = ev.pos() - self._last
            self._last = ev.pos()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            return
        sp = self.mapToScene(ev.pos())
        if self._mode in ("move", "resize") and self.selected is not None:
            cur = self._to_pdf(self._pg, sp)
            r = fitz.Rect(self.selected.rect)
            if self._mode == "move":
                r = r + (cur[0] - self._start[0], cur[1] - self._start[1]) * 2
            else:
                r = fitz.Rect(r.x0, r.y0, max(r.x1 + cur[0] - self._start[0], r.x0 + 2),
                              max(r.y1 + cur[1] - self._start[1], r.y0 + 2))
            self._clear_overlay()
            it = self.scene().addRect(self._srect(self._pg, r), QtGui.QPen(QtGui.QColor(0, 120, 255), 1.5))
            it.setZValue(10)
            self._overlay.append(it)
            return
        if self._pg is None:
            return super().mouseMoveEvent(ev)
        cur = self._to_pdf(self._pg, sp)
        if self._start:
            self._pts = self._pts + [cur] if self.tool == "Pen" else [self._start, cur]
            self._preview()
        elif self._pts:
            self._preview(cur)

    def mouseDoubleClickEvent(self, ev):
        if self.tool == "Select":
            if self.selected and (self.selected.kind == "FreeText" or self.selected.kind == "Text"):
                text, ok = W.QInputDialog.getMultiLineText(self, "Edit text", "Text:", self.selected.comment)
                if ok:
                    self.selected.set_comment(text)
                    self._done([self.selected.page_no])
            return
        if self.tool in POLY_TOOLS and self._pts and self._pg is not None:
            pts, pno, t, d = list(self._pts), self._pg, self.tool, self.doc
            self._reset()
            need = 3 if t in ("Area", "Perimeter", "Volume") else 2
            if len(pts) < need:
                return self.invalidate([pno])
            c = self.color
            if t == "Length":
                _, v = d.add_length(pno, pts); msg = f"Length: {v:.3f} {d.scale_at(pno, pts).unit}"
            elif t == "Polyline":
                d.add_polyline(pno, pts, c, self.width); msg = "Polyline added"
            elif t == "Perimeter":
                _, v = d.add_perimeter(pno, pts); msg = f"Perimeter: {v:.3f} {d.scale_at(pno, pts).unit}"
            elif t == "Area":
                _, v = d.add_area(pno, pts); msg = f"Area: {v:.3f} {d.scale_at(pno, pts).unit}²"
            else:
                _, v = d.add_area(pno, pts, depth=self.depth); msg = f"Volume: {v:.3f} {d.scale_at(pno, pts).unit}³"
            self.status.emit(msg)
            self._done([pno])

    def mouseReleaseEvent(self, ev):
        mode, self._mode = self._mode, None
        if mode == "pan":
            if self.tool == "Pan":
                self.viewport().setCursor(QtCore.Qt.OpenHandCursor)
            click, self._click = getattr(self, "_click", None), None
            if click and click[1] is not None and (ev.pos() - click[0]).manhattanLength() <= 4 and self.tool in ("Select", "Pan"):
                self._follow_link(click[1], click[2])     # a click that did not drag
            return
        sp = self.mapToScene(ev.pos())
        if mode in ("move", "resize") and self.selected is not None:
            cur = self._to_pdf(self._pg, sp)
            m, pno = self.selected, self._pg
            try:
                if mode == "move":
                    dx, dy = cur[0] - self._start[0], cur[1] - self._start[1]
                    if abs(dx) + abs(dy) > 0.5:
                        m.move(dx, dy)
                else:
                    r = m.rect
                    m.resize(fitz.Rect(r.x0, r.y0, max(r.x1 + cur[0] - self._start[0], r.x0 + 2),
                                       max(r.y1 + cur[1] - self._start[1], r.y0 + 2)))
            except ValueError as e:
                self.status.emit(str(e))
            self._start = None
            self.selected = self._refind(m)
            self._done([pno])
            self.selection_changed.emit()
            return
        if not (self._start and self._pg is not None):
            return
        a, b = self._start, self._to_pdf(self._pg, sp)
        pts, pno, self._start, self._pts = self._pts, self._pg, None, []
        self._clear_overlay()
        if abs(a[0] - b[0]) + abs(a[1] - b[1]) < 3 and self.tool not in ("Stamp", "Signature", "Image"):
            return self.invalidate([pno])
        self._commit_drag(pno, a, b, pts)
        self._pg = None

    def _refind(self, m: Markup):
        # A page change keeps the xref but can renumber the page, so look on the old page first, then on every page.
        xref = m._annot.xref if m._gen == self.doc.generation else m._xref
        pages = itertools.chain([m.page_no], range(self.doc.page_count))
        return next((x for p in pages for x in self.doc.markups(page=p) if x.xref == xref), None)   # None if its page was deleted

    def _commit_drag(self, pno, a, b, pts):
        r, t = fitz.Rect(a, b).normalize(), self.tool
        if t in AREA_TOOLS and (r.width < 1 or r.height < 1) and not (t in ("Stamp", "Signature", "Image") and r.width < 20):
            self.status.emit("Drag a region with some width and some height. A straight horizontal or vertical drag has no area.")
            return self.invalidate([pno])
        try:
            self._create_markup(pno, a, b, pts)
        except (ValueError, RuntimeError) as e:     # a failure here must not end the program
            self.status.emit(f"Cannot place that markup: {e}")
            self.invalidate([pno])

    def _create_markup(self, pno, a, b, pts):
        r, t, d, c = fitz.Rect(a, b).normalize(), self.tool, self.doc, self.color
        w, op = self.width, self.opacity
        if t == "Rectangle": d.add_rect(pno, r, c, w, fill=self.fill, opacity=op)
        elif t == "Ellipse": d.add_ellipse(pno, r, c, w, fill=self.fill, opacity=op)
        elif t == "Line": d.add_line(pno, a, b, c, w)
        elif t == "Arrow": d.add_line(pno, a, b, c, w, arrow=True)
        elif t == "Cloud": d.add_cloud(pno, r, c, w)
        elif t == "Highlight": d.add_highlight(pno, r, c if c != (1.0, 0.0, 0.0) else (1, 1, 0))
        elif t == "Underline": d.add_underline(pno, r)
        elif t == "Strikeout": d.add_strikeout(pno, r)
        elif t == "Squiggly": d.add_squiggly(pno, r)
        elif t == "Pen": d.add_freehand(pno, pts, c, w)
        elif t == "Redact":
            d.mark_redaction(pno, r)
            self.status.emit("Redaction marked — use Document ▸ Apply redactions to remove content permanently")
        elif t in ("Text", "Callout"):
            text, ok = W.QInputDialog.getMultiLineText(self, t, "Text:")
            if not (ok and text):
                return self.invalidate([pno])
            if t == "Text":
                d.add_text(pno, r, text, c)
            else:
                d.add_callout(pno, r, text, (r.x0 - 30, r.y1 + 40), c)
        elif t == "Stamp":
            if r.width < 20:
                r = fitz.Rect(a[0], a[1], a[0] + 160, a[1] + 48)
            d.add_stamp(pno, r, self.stamp_text, c if c != (1.0, 0.0, 0.0) else (0, 0.5, 0))
        elif t == "Signature":
            if r.width < 20:
                r = fitz.Rect(a[0], a[1], a[0] + 180, a[1] + 54)
            d.add_signature_text(pno, r)
        elif t == "RectArea": _, v = d.add_rect_area(pno, r); self.status.emit(f"Area: {v:.3f}")
        elif t == "EllipseArea": _, v = d.add_ellipse_area(pno, r); self.status.emit(f"Area: {v:.3f}")
        elif t == "Diameter": _, v = d.add_diameter(pno, a, b); self.status.emit(f"Diameter: {v:.3f}")
        elif t == "Snapshot":
            pix = d.render(pno, 2.0, clip=r)
            img = QtGui.QImage(pix.samples, pix.width, pix.height, pix.stride, QtGui.QImage.Format_RGB888).copy()
            W.QApplication.clipboard().setImage(img)
            self.status.emit(f"Snapshot copied to the clipboard ({img.width()} x {img.height()} px). Paste it into another program.")
            return self.invalidate([pno])
        elif t == "CopyText":
            text = d._page(pno).get_text("text", clip=d._ru(pno, r), sort=True).strip()
            if not text:
                self.status.emit("There is no text in that region. A scanned page needs OCR first (Document > OCR).")
            else:
                W.QApplication.clipboard().setText(text)
                self.status.emit(f"Copied {len(text)} characters to the clipboard.")
            return self.invalidate([pno])
        elif t == "Image":
            path, _ = W.QFileDialog.getOpenFileName(self, "Choose an image", "", "Images (*.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff)")
            if not path:
                return self.invalidate([pno])
            try:
                if r.width < 20:   # a click: keep the picture's own proportions
                    pm = fitz.Pixmap(path)
                    w0 = min(200.0, pm.width)
                    r = fitz.Rect(a[0], a[1], a[0] + w0, a[1] + w0 * pm.height / pm.width)
                d.add_image_stamp(pno, r, path)
            except Exception as e:  # the image libraries raise many different types for a bad file
                self.status.emit(f"Cannot use that image: {e}")
                return self.invalidate([pno])
        elif t == "Link":
            self._add_link(pno, r)
            return self._done([pno])
        elif t == "Calibrate":
            self._calibrate(pno, a, b)
            return self._done(None)
        elif t == "Viewport":
            txt, ok = W.QInputDialog.getText(self, "Viewport scale", "paper inches : real length : unit  (e.g. 0.5:1:ft)", text="0.25:1:ft")
            if ok:
                try:
                    pi, rl, un = txt.split(":")
                    d.add_viewport(pno, r, Scale.from_ratio(float(pi), float(rl), un.strip()))
                    self.status.emit("Viewport added: measurements inside it use its own scale")
                except ValueError as e:
                    self.status.emit(f"Invalid viewport: {e}")
            return self._done(None)
        self._done([pno])

    def _finish_angle(self):
        pts, pno = list(self._pts), self._pg
        self._reset()
        try:
            _, deg = self.doc.add_angle(pno, *pts)
            self.status.emit(f"Angle: {deg:.2f}°")
        except ValueError as e:
            self.status.emit(str(e))
        self._done([pno])

    def _follow_link(self, pno, pt):
        """Follow the link under the point: a page link goes to the page, a web link opens in the browser."""
        try:
            links = self.doc.links(pno)
        except Exception:
            return
        p = self.doc._tu(pno, pt)
        for l in links:
            if not fitz.Rect(l["from"]).contains(p):
                continue
            if l["kind"] == fitz.LINK_GOTO and 0 <= l.get("page", -1) < self.doc.page_count:
                self.goto_page(l["page"])
                self.status.emit(f"Went to page {l['page'] + 1}.")
            elif l["kind"] == fitz.LINK_URI:
                uri = l.get("uri", "")
                if uri.lower().startswith(("http://", "https://", "mailto:")):
                    QtGui.QDesktopServices.openUrl(QtCore.QUrl(uri))
                    self.status.emit(f"Opened {uri}")
                else:   # a PDF can hold file: or javascript: links; they are never opened from here
                    self.status.emit(f"Did not open the link {uri!r}: only page, web, and e-mail links are followed.")
            else:       # launch links (a file or a program), named destinations, and anything else
                target = l.get("file") or l.get("name") or "this target"
                self.status.emit(f"Did not open the link ({target}): only page, web, and e-mail links are followed.")
            return

    def _add_link(self, pno, r):
        """Ask for a web address or a page number, and make the dragged region a link."""
        text, ok = W.QInputDialog.getText(self, "Link", "Web address (https://…) or page number:")
        text = text.strip()
        if not ok or not text:
            return
        if text.isdigit():
            n = int(text)
            if not 1 <= n <= self.doc.page_count:
                return self.status.emit(f"There is no page {n}. The document has {self.doc.page_count} page(s).")
            self.doc.add_link_goto(pno, r, n - 1)
            return self.status.emit(f"Link to page {n} added. Click it in a PDF viewer to follow it.")
        if text.lower().startswith("www."):
            text = "https://" + text
        if not text.lower().startswith(("http://", "https://", "mailto:")):
            return self.status.emit("A link needs a page number or an address that starts with http://, https://, or mailto:")
        self.doc.add_link_uri(pno, r, text)
        self.status.emit(f"Link to {text} added.")

    def _calibrate(self, pno, a, b):
        ln, ok = W.QInputDialog.getDouble(self, "Calibrate", "Real length of the dragged segment:", 10, 1e-6, 1e9, 3)
        if not ok:
            return
        unit, ok = W.QInputDialog.getItem(self, "Calibrate", "Unit:", list(UNITS), 4, False)
        if not ok:
            return
        scope, ok = W.QInputDialog.getItem(self, "Calibrate", "Apply to:", ["This page", "All pages"], 0, False)
        if not ok:
            return
        try:
            sc = Scale.from_calibration(a, b, ln, unit)
        except ValueError as e:
            return self.status.emit(str(e))
        if scope == "All pages":
            self.doc.set_scale(sc, reset_pages=True)
        else:
            self.doc.set_scale(sc, page=pno)
        self.status.emit(f"Scale set: {ln} {unit} = {fitz.Point(a).distance_to(b):.1f} pt ({scope.lower()})")

    def _reset(self):
        self._pts, self._start, self._pg = [], None, None
        self._clear_overlay()

    def cancel(self):
        self._reset()
        self.tool_chest_item = None

    def _preview(self, extra=None):
        self._clear_overlay()
        if self._pg is None:
            return
        pts = self._pts + ([extra] if extra else [])
        if not pts:
            return
        sp = [self._to_scene(self._pg, p) for p in pts]
        path = QtGui.QPainterPath()
        if self.tool in ("Rectangle", "Cloud", "Highlight", "Underline", "Strikeout", "Squiggly", "Text", "Callout",
                         "Redact", "RectArea", "Stamp", "Signature") and len(sp) == 2:
            path.addRect(QtCore.QRectF(sp[0], sp[1]).normalized())
        elif self.tool in ("Ellipse", "EllipseArea") and len(sp) == 2:
            path.addEllipse(QtCore.QRectF(sp[0], sp[1]).normalized())
        else:
            path.moveTo(sp[0])
            for p in sp[1:]:
                path.lineTo(p)
        it = self.scene().addPath(path, QtGui.QPen(QtGui.QColor(0, 120, 255), 1.5, QtCore.Qt.DashLine))
        it.setZValue(10)
        self._overlay.append(it)

    def _done(self, pages):
        self.invalidate(pages)
        self.changed.emit()
        if self.tool not in ("Select", "Pan"):
            self.tool_done.emit()

    def contextMenuEvent(self, ev):
        sp = self.mapToScene(ev.pos())
        pno = self.page_at(sp)
        if pno is None:
            return
        pt = self._to_pdf(pno, sp)
        hit = self.doc.markup_at(pno, pt, tol=4 / self.zoom)
        if hit is not None:
            self.select(hit)
        self.context_requested.emit(hit, ev.globalPos(), pno, pt)

    def wheelEvent(self, ev):
        if ev.modifiers() & QtCore.Qt.ControlModifier:
            # scale what is on screen now, keeping the point under the cursor in place; render when the wheel stops
            pos = ev.pos()
            now = self._wheel_zoom[0] if self._wheel_zoom else self.zoom
            z = max(ZOOM_MIN, min(ZOOM_MAX, now * (1.15 if ev.angleDelta().y() > 0 else 1 / 1.15)))
            if z == now:                                  # already at the limit
                return
            keep = self._doc_point(pos)
            self._wheel_zoom = (z, pos)
            self._hold_render = True
            self.setTransform(QtGui.QTransform.fromScale(z / self.zoom, z / self.zoom))
            if keep is not None:
                self._put_under(pos, *keep)
            self._settle_timer.start()
        else:
            self._settle_wheel_zoom()
            super().wheelEvent(ev)

    def _settle_wheel_zoom(self):
        """Lay out and render at the zoom the wheel asked for (when a wheel zoom is waiting)."""
        if self._wheel_zoom:
            self.set_zoom(*self._wheel_zoom)

    def keyPressEvent(self, ev):
        if ev.key() == QtCore.Qt.Key_Escape:
            self.cancel()
            self.invalidate()
        elif ev.key() in (QtCore.Qt.Key_Delete, QtCore.Qt.Key_Backspace) and self.selected is not None:
            pno = self.selected.page_no
            self.doc.delete(self.selected)
            self.select(None)
            self._done([pno])
        else:
            super().keyPressEvent(ev)
