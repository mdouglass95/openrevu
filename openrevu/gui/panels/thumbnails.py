"""The Thumbnails panel and its page menu."""
from __future__ import annotations

from PyQt5 import QtCore, QtGui, QtWidgets as W


class ThumbnailsPanelMixin:
    """Mixed into Main: the Thumbnails panel."""

    def _build_thumbs_panel(self):
        self.thumbs = W.QListWidget(viewMode=W.QListView.IconMode, iconSize=QtCore.QSize(100, 100),
                                    gridSize=QtCore.QSize(108, 128), resizeMode=W.QListView.Adjust,
                                    movement=W.QListView.Static, wordWrap=True)
        self.thumbs.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.thumbs.setSelectionMode(W.QAbstractItemView.ExtendedSelection)
        self.thumbs.itemClicked.connect(lambda it: self.cv and self.cv.goto_page(self.thumbs.row(it)))
        self.thumbs.customContextMenuRequested.connect(self._thumb_menu)
        self.panels.add(self.thumbs, "Thumbnails", "thumbnails", QtCore.Qt.LeftDockWidgetArea)

    def refresh_thumbs(self):
        self.thumbs.clear()
        d = self.doc
        if not d:
            return
        for i in range(d.page_count):
            self.thumbs.addItem(W.QListWidgetItem(f"{d.page_label(i) or i + 1}"))
        self._thumb_next = 0
        self._thumb_doc = d
        QtCore.QTimer.singleShot(0, self._thumb_tick)

    def _thumb_tick(self):
        d = getattr(self, "_thumb_doc", None)
        if d is None or d is not self.doc or self.thumbs.count() != d.page_count:
            return
        for _ in range(4):
            i = self._thumb_next
            if i >= d.page_count:
                return
            try:
                pix = d.thumbnail(i, 100)
            except Exception:
                return
            img = QtGui.QImage(pix.samples, pix.width, pix.height, pix.stride, QtGui.QImage.Format_RGB888)
            self.thumbs.item(i).setIcon(QtGui.QIcon(QtGui.QPixmap.fromImage(img.copy())))
            self._thumb_next += 1
        QtCore.QTimer.singleShot(5, self._thumb_tick)

    def _thumb_menu(self, pos):
        if not self.cv:
            return
        rows = sorted({self.thumbs.row(i) for i in self.thumbs.selectedItems()})
        if not rows:
            return
        m = W.QMenu(self)
        acts = {
            m.addAction("Rotate clockwise"): lambda: self._run(self.doc.rotate_pages, rows, 90, structural=True),
            m.addAction("Rotate counter-clockwise"): lambda: self._run(self.doc.rotate_pages, rows, -90, structural=True),
            m.addAction("Delete page(s)"): lambda: self._run(self.doc.delete_pages, rows, structural=True),
            m.addAction("Insert blank page after"): lambda: self._run(self.doc.insert_blank, rows[-1] + 1, structural=True),
            m.addAction("Move up"): lambda: self._run(self.doc.move_page, rows[0], max(0, rows[0] - 1), structural=True),
            m.addAction("Move down"): lambda: self._run(self.doc.move_page, rows[0], min(self.doc.page_count - 1, rows[0] + 1), structural=True),
        }
        a = m.exec_(self.thumbs.mapToGlobal(pos))
        if a in acts:
            acts[a]()
            self.refresh_thumbs()
