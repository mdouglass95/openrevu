"""The Properties panel and the custom columns."""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets as W

from ...core import STATUSES
from ...icons import tool_icon
from ..ops import ERRORS
from .widgets import Section, compact_form, muted_label


def custom_text(v) -> str:
    """A custom column value as text that reads back to the same value (1234567 is not shown as 1.23457e+06)."""
    if v is None or v == "":
        return ""
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() and abs(v) < 1e15 else repr(v)
    return str(v)


def _swatch_text(rgb) -> str:
    """A coloured square and the hex of a PDF colour (floats 0..1), or "None"."""
    if not rgb or len(rgb) != 3:
        return "None"
    hexa = "#" + "".join(f"{round(c * 255):02x}" for c in rgb)
    return f'<span style="color:{hexa}">■</span> {hexa}'


class PropertiesPanelMixin:
    """Mixed into Main: the Properties panel and custom columns."""

    def _build_properties_panel(self):
        self.p_subject = W.QLineEdit()
        self.p_comment = W.QPlainTextEdit(maximumHeight=54)
        self.p_status = W.QComboBox()
        self.p_status.addItems([s or "(none)" for s in STATUSES])
        self.p_replies = W.QListWidget(maximumHeight=70)
        self.p_reply = W.QLineEdit(placeholderText="Write a reply, then press Enter")
        self.p_info = muted_label("")
        self.p_info.setWordWrap(True)
        self.p_custom_form = compact_form()          # one editor for each custom column
        self.p_custom_editors: dict = {}
        self._cols_sig = None
        general = compact_form()
        general.addRow(self.p_info)
        general.addRow(muted_label("Subject"), self.p_subject)
        general.addRow(muted_label("Status"), self.p_status)
        general.addRow(muted_label("Comment"), self.p_comment)
        general.addRow(self.p_custom_form)
        general.addRow(muted_label("Replies"), self.p_replies)
        general.addRow(self.p_reply)
        # the Properties toolbar edits colour, width and opacity; this section shows what the markup has
        self.p_appearance = {name: W.QLabel(textFormat=QtCore.Qt.RichText) for name in ("Line colour", "Fill colour", "Width", "Opacity")}
        appearance = compact_form()
        for name, lbl in self.p_appearance.items():
            appearance.addRow(muted_label(name), lbl)
        self.p_sections = W.QWidget()
        sl = W.QVBoxLayout(self.p_sections)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(6)
        sl.addWidget(Section("General", general))
        sl.addWidget(Section("Appearance", appearance))
        self.p_empty = muted_label("Select a markup to see its properties.")
        self.p_empty.setWordWrap(True)
        body = W.QWidget()
        bl = W.QVBoxLayout(body)
        bl.setContentsMargins(8, 6, 8, 6)
        bl.addWidget(self.p_empty)
        bl.addWidget(self.p_sections)
        bl.addStretch(1)
        pw = W.QScrollArea(widgetResizable=True, frameShape=W.QFrame.NoFrame)
        pw.setWidget(body)
        self.p_sections.hide()
        self.p_subject.editingFinished.connect(lambda: self._prop(lambda m: m.set_subject(self.p_subject.text())))
        self.p_comment.installEventFilter(self)
        self.p_status.activated.connect(lambda i: self._prop(lambda m: m.set_status(STATUSES[i])))
        self.p_reply.returnPressed.connect(self._add_reply)
        self.panels.add(pw, "Properties", "properties", QtCore.Qt.RightDockWidgetArea)

    def eventFilter(self, obj, ev):
        if obj is self.p_comment and ev.type() == QtCore.QEvent.FocusOut:
            self._prop(lambda m: m.set_comment(self.p_comment.toPlainText()), only_if_changed=True)
        return super().eventFilter(obj, ev)

    def _load_props(self):
        m = self._selected()
        self.p_empty.setVisible(m is None)
        self.p_sections.setVisible(m is not None)
        if m is None:
            return
        r = m.measurement()
        self.p_info.setText(f"{m.kind} on page {m.page_no + 1}" + (f"\n{self.doc.fmt(*r)}" if r else ""))
        self.p_subject.setText(m.subject)
        self.p_comment.setPlainText(m.comment)
        self.p_status.setCurrentIndex(STATUSES.index(m.status) if m.status in STATUSES else 0)
        self.p_replies.clear()
        for a, t in m.replies():
            self.p_replies.addItem(f"{a}: {t}")
        cv = m.custom()
        for name, (_col, ed) in self.p_custom_editors.items():
            (ed.setCurrentText if isinstance(ed, W.QComboBox) else ed.setText)(custom_text(cv.get(name, "")))
        ap, rows = m.appearance, self.p_appearance
        rows["Line colour"].setText(_swatch_text(ap.stroke))
        rows["Fill colour"].setText(_swatch_text(ap.fill))
        rows["Width"].setText(f"{ap.width:g}")
        rows["Opacity"].setText(f"{ap.opacity:.2f}")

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
            self.cv.reload()                   # the edit was rolled back, so `m` is stale: re-find the selection and reload the fields
            return False
        self.cv.invalidate([m.page_no])
        self._after_change()
        return True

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
            self.p_custom_form.addRow(muted_label(col["name"]), ed)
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
