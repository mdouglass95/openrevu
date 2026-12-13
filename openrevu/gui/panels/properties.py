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


def _swatch_text(rgb) -> str:
    """A coloured square and the hex of a PDF colour (floats 0..1), or "None"."""
    if not rgb or len(rgb) != 3:
        return "None"
    hexa = "#" + "".join(f"{round(c * 255):02x}" for c in rgb)
    return f'<span style="color:{hexa}">■</span> {hexa}'


def _label(text: str) -> W.QLabel:
    lbl = W.QLabel(text)
    lbl.setProperty("role", "muted")
    return lbl


def _compact_form() -> W.QFormLayout:
    """A label/value grid: muted labels on the left, the values filling the rest."""
    form = W.QFormLayout()
    form.setContentsMargins(0, 0, 0, 0)
    form.setHorizontalSpacing(8)
    form.setVerticalSpacing(4)
    form.setLabelAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignTop)
    form.setFieldGrowthPolicy(W.QFormLayout.AllNonFixedFieldsGrow)
    return form


class Section(W.QWidget):
    """A titled group of rows that folds away when its header is clicked."""

    def __init__(self, title: str, form: W.QFormLayout):
        super().__init__()
        self.title = title
        self.body = W.QWidget()
        self.body.setLayout(form)
        self.header = W.QPushButton(flat=True, objectName="sectionHeader")
        self.header.clicked.connect(lambda: self.set_open(self.body.isHidden()))
        col = W.QVBoxLayout(self)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(2)
        col.addWidget(self.header)
        col.addWidget(self.body)
        self.set_open(True)

    def set_open(self, on: bool):
        self.body.setVisible(on)
        self.header.setText(f"{'▾' if on else '▸'}  {self.title}")


class PropertiesPanelMixin:
    """Mixed into Main: the Properties panel and custom columns."""

    def _build_properties_panel(self):
        self.p_subject = W.QLineEdit()
        self.p_comment = W.QPlainTextEdit(maximumHeight=54)
        self.p_status = W.QComboBox()
        self.p_status.addItems([s or "(none)" for s in STATUSES])
        self.p_replies = W.QListWidget(maximumHeight=70)
        self.p_reply = W.QLineEdit(placeholderText="Write a reply, then press Enter")
        self.p_info = _label("")
        self.p_info.setWordWrap(True)
        self.p_custom_form = _compact_form()          # one editor for each custom column
        self.p_custom_editors: dict = {}
        self._cols_sig = None
        general = _compact_form()
        general.addRow(self.p_info)
        general.addRow(_label("Subject"), self.p_subject)
        general.addRow(_label("Status"), self.p_status)
        general.addRow(_label("Comment"), self.p_comment)
        general.addRow(self.p_custom_form)
        general.addRow(_label("Replies"), self.p_replies)
        general.addRow(self.p_reply)
        # the Properties toolbar edits colour, width and opacity; this section shows what the markup has
        self.p_appearance = {name: W.QLabel(textFormat=QtCore.Qt.RichText) for name in ("Line colour", "Fill colour", "Width", "Opacity")}
        appearance = _compact_form()
        for name, lbl in self.p_appearance.items():
            appearance.addRow(_label(name), lbl)
        self.p_sections = W.QWidget()
        sl = W.QVBoxLayout(self.p_sections)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(6)
        sl.addWidget(Section("General", general))
        sl.addWidget(Section("Appearance", appearance))
        self.p_empty = _label("Select a markup to see its properties.")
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
        self.right_panels.add(pw, "Properties", "properties")

    def eventFilter(self, obj, ev):
        if obj is self.p_comment and ev.type() == QtCore.QEvent.FocusOut:
            self._prop(lambda m: m.set_comment(self.p_comment.toPlainText()), only_if_changed=True)
        return super().eventFilter(obj, ev)

    def _load_props(self):
        m = self._selected()
        panel = (self.p_subject, self.p_comment, self.p_status, self.p_reply)
        for w in panel:
            w.blockSignals(True)
        for w in panel:
            w.setEnabled(m is not None)
        self.p_replies.clear()
        self.p_empty.setVisible(m is None)
        self.p_sections.setVisible(m is not None)
        if m is not None:
            try:
                r = m.measurement()
                self.p_info.setText(f"{m.kind} on page {m.page_no + 1}" + (f"\n{self.doc.fmt(*r)}" if r else ""))
                self.p_subject.setText(m.subject)
                self.p_comment.setPlainText(m.comment)
                self.p_status.setCurrentIndex(STATUSES.index(m.status) if m.status in STATUSES else 0)
                for a, t in m.replies():
                    self.p_replies.addItem(f"{a}: {t}")
                cv = m.custom()
                for name, (col, ed) in self.p_custom_editors.items():
                    val = custom_text(cv.get(name, ""))
                    ed.blockSignals(True)
                    (ed.setCurrentText if isinstance(ed, W.QComboBox) else ed.setText)(val)
                    ed.blockSignals(False)
                    ed.setEnabled(True)
                a = m.annot
                ap = self.p_appearance
                ap["Line colour"].setText(_swatch_text(a.colors.get("stroke")))
                ap["Fill colour"].setText(_swatch_text(a.colors.get("fill")))
                ap["Width"].setText(f"{a.border.get('width', 1):g}")
                ap["Opacity"].setText(f"{a.opacity if a.opacity >= 0 else 1:.2f}")
            except Exception:
                pass
        else:
            for _col, ed in self.p_custom_editors.values():
                ed.setEnabled(False)
            self.p_info.setText("")
            self.p_subject.clear()
            self.p_comment.clear()
        for w in panel:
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
            self.p_custom_form.addRow(_label(col["name"]), ed)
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
