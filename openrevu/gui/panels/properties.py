"""The Properties panel and the custom columns."""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets as W

from ...core import STATUSES
from ...icons import tool_icon
from ..ops import ERRORS


def custom_text(v) -> str:
    """A custom column value as text that reads back to the same value (1234567 is not shown as 1.23457e+06)."""
    if v is None or v == "":
        return ""
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() and abs(v) < 1e15 else repr(v)
    return str(v)


class PropertiesPanelMixin:
    """Mixed into Main: the Properties panel and custom columns."""

    def _build_properties_panel(self):
        pw = W.QWidget()
        pouter = W.QVBoxLayout(pw)
        pform = W.QWidget()
        pl = W.QFormLayout(pform)
        pl.setContentsMargins(0, 0, 0, 0)
        pouter.addWidget(pform)
        pouter.addStretch(1)
        self.p_subject = W.QLineEdit()
        self.p_comment = W.QPlainTextEdit(maximumHeight=80)
        self.p_status = W.QComboBox()
        self.p_status.addItems([s or "(none)" for s in STATUSES])
        self.p_replies = W.QListWidget(maximumHeight=110)
        self.p_reply = W.QLineEdit(placeholderText="Write a reply, then press Enter")
        self.p_info = W.QLabel("Select a markup to see its properties.")
        self.p_info.setWordWrap(True)
        self.p_info.setProperty("role", "muted")
        pl.addRow(self.p_info)
        self.p_custom_form = W.QFormLayout()          # one editor for each custom column
        self.p_custom_editors: dict = {}
        self._cols_sig = None
        for lbl, w in (("Subject", self.p_subject), ("Comment", self.p_comment), ("Status", self.p_status)):
            pl.addRow(lbl, w)
        pl.addRow(self.p_custom_form)
        for lbl, w in (("Replies", self.p_replies), ("", self.p_reply)):
            pl.addRow(lbl, w)
        self.p_subject.editingFinished.connect(lambda: self._prop(lambda m: m.set_subject(self.p_subject.text())))
        self.p_comment.installEventFilter(self)
        self.p_status.activated.connect(lambda i: self._prop(lambda m: m.set_status(STATUSES[i])))
        self.p_reply.returnPressed.connect(self._add_reply)
        self._add_panel(self.right_tabs, pw, "Properties", "properties")

    def eventFilter(self, obj, ev):
        if obj is self.p_comment and ev.type() == QtCore.QEvent.FocusOut:
            self._prop(lambda m: m.set_comment(self.p_comment.toPlainText()), only_if_changed=True)
        return super().eventFilter(obj, ev)

    def _load_props(self):
        m = self._selected()
        panel = (self.p_subject, self.p_comment, self.p_status, self.p_reply)
        for w in panel + (self.w_width, self.w_opacity):
            w.blockSignals(True)
        self._busy = True
        for w in panel:
            w.setEnabled(m is not None)
        self.p_replies.clear()
        if m is not None:
            try:
                r = m.measurement()
                self.p_info.setText(f"{m.kind} on page {m.page_no + 1}" + (f"\n{self.doc.fmt(*r)}" if r else ""))
                self.p_subject.setText(m.subject)
                self.p_comment.setPlainText(m.comment)
                self.p_status.setCurrentIndex(STATUSES.index(m.status) if m.status in STATUSES else 0)
                colors = m.annot.colors
                if colors.get("stroke"):
                    self._paint_swatch(self.btn_stroke, tuple(colors["stroke"]))
                self._paint_swatch(self.btn_fill, tuple(colors["fill"]) if colors.get("fill") else None)
                self.w_width.setValue(m.annot.border.get("width", 1) or 1)
                self.w_opacity.setValue(m.annot.opacity if m.annot.opacity >= 0 else 1)
                for a, t in m.replies():
                    self.p_replies.addItem(f"{a}: {t}")
                cv = m.custom()
                for name, (col, ed) in self.p_custom_editors.items():
                    val = custom_text(cv.get(name, ""))
                    ed.blockSignals(True)
                    (ed.setCurrentText if isinstance(ed, W.QComboBox) else ed.setText)(val)
                    ed.blockSignals(False)
                    ed.setEnabled(True)
            except Exception:
                pass
        else:
            for _col, ed in self.p_custom_editors.values():
                ed.setEnabled(False)
            self.p_info.setText("Select a markup to see its properties.")
            self.p_subject.clear()
            self.p_comment.clear()
            self._paint_swatch(self.btn_stroke, self.color)
            self._paint_swatch(self.btn_fill, self.fill_color)
            self.w_width.setValue(self.cv.width if self.cv else 1.5)
            self.w_opacity.setValue(self.cv.opacity if self.cv else 1.0)
        self._busy = False
        for w in panel + (self.w_width, self.w_opacity):
            w.blockSignals(False)

    def _prop(self, fn, only_if_changed=False):
        m = self._selected()
        if m is None:
            return
        if only_if_changed and self.p_comment.toPlainText() == m.comment:
            return
        try:
            fn(m)
        except ERRORS as e:
            self.statusBar().showMessage(str(e))
            return self._load_props()          # put the stored value back into the field that was refused
        self.cv.invalidate([m.page_no])
        self._after_change()

    def _rebuild_custom_fields(self):
        """One editor per custom column in the Properties panel. Rebuilt only when the columns change."""
        cols = self.doc.columns if self.doc else []
        sig = repr(cols)
        if sig == self._cols_sig:
            return
        self._cols_sig = sig
        while self.p_custom_form.rowCount():
            self.p_custom_form.removeRow(0)
        self.p_custom_editors = {}
        for col in cols:
            if col["type"] == "choice":
                ed = W.QComboBox()
                ed.addItems([""] + col["choices"])
                ed.activated.connect(lambda _i, n=col["name"], e=ed: self._commit_custom(n, e.currentText()))
            else:
                ed = W.QLineEdit(placeholderText="number" if col["type"] == "number" else "")
                ed.editingFinished.connect(lambda n=col["name"], e=ed: self._commit_custom(n, e.text()))
            ed.setEnabled(False)
            self.p_custom_form.addRow(col["name"], ed)
            self.p_custom_editors[col["name"]] = (col, ed)

    def _commit_custom(self, name, text):
        """Save a custom value, but only if it changed. (editingFinished also fires when the field just loses focus.)"""
        m = self._selected()
        if m is None or text.strip() == custom_text(m.custom().get(name)):
            return
        self._prop(lambda mk: mk.set_custom(name, text))

    def _header_menu(self, pos):
        if not self._need_doc():
            return
        menu = W.QMenu(self)
        menu.addAction(tool_icon("add"), "Add column…").triggered.connect(self.add_column_dialog)
        if self.doc.columns:
            rm = menu.addMenu(tool_icon("delete"), "Remove column")
            for c in self.doc.columns:
                rm.addAction(c["name"]).triggered.connect(lambda _=False, n=c["name"]: self.remove_column(n))
        menu.exec_(self.mk_table.horizontalHeader().mapToGlobal(pos))

    def add_column_dialog(self):
        if not self._need_doc():
            return
        v = self._form_dialog("Add a column", [("Name", ""), ("Type (text, number, choice)", "text"), ("Choices (separate with commas)", "")])
        if v and self._run(self.doc.add_column, v["Name"], v["Type (text, number, choice)"].strip().lower(),
                           v["Choices (separate with commas)"].split(",")) is not None:
            self.refresh_markups()

    def remove_column(self, name):
        if self._need_doc() and self._run(self.doc.remove_column, name) is not None:
            self.refresh_markups()

    def _add_reply(self):
        m = self._selected()
        if m is not None and self.p_reply.text().strip():
            self.doc.add_reply(m, self.p_reply.text().strip())
            self.p_reply.clear()
            self.cv.invalidate([m.page_no])
            self._after_change()
