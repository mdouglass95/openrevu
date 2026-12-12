"""Undo, redo, copy, paste, delete and the context menus."""
from __future__ import annotations

from PyQt5 import QtWidgets as W

from ..core import STATUSES
from ..icons import tool_icon
from .ops import ERRORS


class EditMixin:
    """Mixed into Main: editing markups."""

    def build_context_menu(self, markup, pno=None, pt=None) -> W.QMenu:
        """Menu for a markup (or for empty page space when markup is None)."""
        menu = W.QMenu(self)
        if markup is None:
            a = menu.addAction("Paste here")
            a.setEnabled(self.clipboard is not None)
            a.triggered.connect(lambda: self.paste_markup(pno, pt))
            return menu
        menu.addAction(tool_icon("properties"), "Properties").triggered.connect(lambda: self.show_panel("Properties"))
        menu.addSeparator()
        menu.addAction(tool_icon("copy"), "Copy").triggered.connect(self.copy_markup)
        menu.addAction(tool_icon("duplicate"), "Duplicate").triggered.connect(lambda: (self.copy_markup(), self.paste_markup()))
        menu.addAction(tool_icon("delete"), "Delete").triggered.connect(self.delete_selected)
        menu.addSeparator()
        sm = menu.addMenu("Set status")
        for s in STATUSES:
            a = sm.addAction(s or "(none)")
            a.setCheckable(True)
            a.setChecked(markup.status == s)
            a.triggered.connect(lambda _=False, st=s: self._prop(lambda m: m.set_status(st)))
        menu.addAction(tool_icon("reply"), "Reply…").triggered.connect(self._reply_dialog)
        menu.addSeparator()
        menu.addAction(tool_icon("toolchest"), "Add to Tool Chest…").triggered.connect(self.chest_add)
        return menu

    def _canvas_menu(self, markup, gpos, pno, pt):
        self.build_context_menu(markup, pno, pt).exec_(gpos)

    def _table_menu(self, pos):
        rows = self.mk_table.selectionModel().selectedRows()
        row = self.mk_table.rowAt(pos.y())
        if row < 0 or not self.cv:
            return
        self.mk_table.selectRow(row)
        m = self._selected()
        if m is not None:
            self.build_context_menu(m).exec_(self.mk_table.viewport().mapToGlobal(pos))

    def _reply_dialog(self):
        m = self._selected()
        if m is None:
            return
        t, ok = W.QInputDialog.getText(self, "Reply", "Reply:")
        if ok and t.strip():
            self.doc.add_reply(m, t.strip())
            self.cv.invalidate([m.page_no])
            self._after_change()

    def undo(self):
        if self._need_doc():
            if self.doc.undo():
                self.cv.reload(); self._after_change(); self.refresh_thumbs(); self.refresh_toc(); self.refresh_layers()
            else:
                self.statusBar().showMessage("Nothing to undo.")

    def redo(self):
        if self._need_doc():
            if self.doc.redo():
                self.cv.reload(); self._after_change(); self.refresh_thumbs(); self.refresh_toc(); self.refresh_layers()
            else:
                self.statusBar().showMessage("Nothing to redo.")

    def copy_markup(self):
        m = self._selected()
        if m is None:
            return
        if not m.can_copy:
            return self.statusBar().showMessage(f"A {m.subject or m.kind} markup cannot be copied. Place a new one instead.")
        try:
            self.clipboard = m.to_dict()
        except ERRORS as e:
            self.statusBar().showMessage(str(e))

    def paste_markup(self, pno=None, pt=None):
        """Paste the copied markup: at a clicked point if given, otherwise offset slightly on the current page."""
        if not (self._need_doc() and self.clipboard):
            return
        page = self.cv.current_page() if pno is None else pno
        off = (12, 12) if pt is None else (pt[0] - self.clipboard["rect"][0], pt[1] - self.clipboard["rect"][1])
        self._run(self.doc.add_from_dict, page, self.clipboard, off, msg="Pasted")

    def delete_selected(self):
        m = self._selected()
        if m is not None:
            pno = m.page_no
            self.cv.select(None)  # clear first: the panels must not touch a deleted markup
            self._run(self.doc.delete, m)
            self.cv.invalidate([pno])
