"""The Bookmarks panel (the table of contents)."""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets as W

from ...icons import tool_icon


class BookmarksPanelMixin:
    """Mixed into Main: the Bookmarks panel."""

    def _build_bookmarks_panel(self):
        bw = W.QWidget()
        bl = W.QVBoxLayout(bw)
        self.toc = W.QTreeWidget(headerHidden=True)
        self.toc.itemClicked.connect(lambda it, _: self.cv and self.cv.goto_page(it.data(0, QtCore.Qt.UserRole) - 1))
        bl.addWidget(self.toc)
        row = W.QHBoxLayout()
        for text, icon, tip, fn in (("Add", "add", "Add a bookmark for the current page", self.add_bookmark),
                                    ("Remove", "delete", "Remove the selected bookmark", self.remove_bookmark),
                                    ("Auto", "auto", "Make bookmarks from the sheet numbers", self.auto_bookmarks)):
            b = W.QPushButton(tool_icon(icon), text)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, f=fn: f())
            row.addWidget(b)
        bl.addLayout(row)
        self.panels.add(bw, "Bookmarks", "bookmark", QtCore.Qt.LeftDockWidgetArea)

    def refresh_toc(self):
        self.toc.clear()
        d = self.doc
        if not d:
            return
        stack: list = []
        for lvl, title, page in d.toc():
            item = W.QTreeWidgetItem([title])
            item.setData(0, QtCore.Qt.UserRole, max(1, page))
            while len(stack) >= lvl:
                stack.pop()
            (stack[-1] if stack else self.toc.invisibleRootItem()).addChild(item)
            stack.append(item)
        self.toc.expandAll()

    def add_bookmark(self):
        if self._need_doc():
            t, ok = W.QInputDialog.getText(self, "Bookmark", "Title:")
            if ok and t:
                if self._run(self.doc.add_bookmark, t, self.cv.current_page()):
                    self.refresh_toc()

    def remove_bookmark(self):
        it = self.toc.currentItem()
        if it and self._need_doc():
            toc = [e for e in self.doc.toc() if not (e[1] == it.text(0) and e[2] == it.data(0, QtCore.Qt.UserRole))]
            if self._run(self.doc.set_toc, toc):
                self.refresh_toc()
