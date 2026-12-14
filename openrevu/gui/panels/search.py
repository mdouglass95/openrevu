"""The Search panel."""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets as W


class SearchPanelMixin:
    """Mixed into Main: the Search panel."""

    def _build_search_panel(self):
        self._hits: list = []
        sw = W.QWidget()
        sl = W.QVBoxLayout(sw)
        self.search_edit = W.QLineEdit(placeholderText="Search text, then press Enter")
        self.search_edit.returnPressed.connect(self.do_search)
        self.search_list = W.QListWidget()
        self.search_list.itemClicked.connect(self._goto_hit)
        sl.addWidget(self.search_edit)
        sl.addWidget(self.search_list)
        self.panels.add(sw, "Search", "search", QtCore.Qt.LeftDockWidgetArea)

    def do_search(self):
        if not self._need_doc() or not self.search_edit.text():
            return
        self._hits = self.doc.search(self.search_edit.text())
        self.search_list.clear()
        for p, r in self._hits:
            self.search_list.addItem(f"Page {p + 1}   ({r.x0:.0f}, {r.y0:.0f})")
        self.cv.set_hits(self._hits)
        self.statusBar().showMessage(f"{len(self._hits)} match(es)")
        if self._hits:
            self._goto_hit_idx(0)

    def _goto_hit_idx(self, i):
        p, r = self._hits[i]
        self.search_list.setCurrentRow(i)
        self.cv.goto_page(p, max(0, r.y0 - 100))

    def _goto_hit(self, it):
        self._goto_hit_idx(self.search_list.row(it))

    def next_hit(self):
        if self._hits:
            self._goto_hit_idx((self.search_list.currentRow() + 1) % len(self._hits))
