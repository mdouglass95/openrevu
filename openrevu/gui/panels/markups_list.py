"""The Markups List and the Measurements panel that is filled with it."""
from __future__ import annotations

from PyQt5 import QtCore, QtGui, QtWidgets as W

from ...core import STATUSES, unit_label
from ...icons import tool_icon
from ...theme import ROW_PX
from .properties import custom_text


class ElidedLabel(W.QLabel):
    """A label that gives up its width before it gives up the layout, and shows the full text as its tooltip."""

    def __init__(self):
        super().__init__()
        self.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Preferred)
        self.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)

    def setText(self, text):
        super().setText(text)
        self.setToolTip(text)

    def paintEvent(self, _ev):
        p = QtGui.QPainter(self)
        p.setPen(self.palette().color(QtGui.QPalette.WindowText))
        p.drawText(self.rect(), int(self.alignment()), self.fontMetrics().elidedText(self.text(), QtCore.Qt.ElideRight, self.width()))


class MarkupsListPanelMixin:
    """Mixed into Main: the Markups List and Measurements."""

    def _build_measurements_panel(self):
        mw = W.QWidget()
        ml = W.QVBoxLayout(mw)
        self.scale_lbl = W.QLabel()
        self.scale_lbl.setWordWrap(True)
        ml.addWidget(self.scale_lbl)
        row = W.QHBoxLayout()
        for text, icon, tip, fn in (("Calibrate", "Calibrate", "Drag across a known dimension", lambda: self.set_tool("Calibrate")),
                                    ("Ratio…", "measure", "Set the scale as a ratio", self.scale_ratio),
                                    ("Viewport", "Viewport", "Give a region of the page its own scale", lambda: self.set_tool("Viewport"))):
            b = W.QPushButton(tool_icon(icon), text)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, f=fn: f())
            row.addWidget(b)
        ml.addLayout(row)
        self.meas_table = W.QTableWidget(0, 4, editTriggers=W.QAbstractItemView.NoEditTriggers)
        self.meas_table.setHorizontalHeaderLabels(["Subject", "Items", "Total", "Unit"])
        self.meas_table.horizontalHeader().setStretchLastSection(True)
        self.meas_table.verticalHeader().hide()
        ml.addWidget(self.meas_table)
        b = W.QPushButton("Export summary (CSV)…")
        b.clicked.connect(lambda: self._export("summary"))
        ml.addWidget(b)
        self.right_panels.add(mw, "Measurements", "measure")

    def _build_markups_list(self):
        self._rows: list = []                 # the markup behind each Markups List row
        mkw = W.QWidget()
        mkl = W.QVBoxLayout(mkw)
        mkl.setContentsMargins(6, 4, 6, 4)
        mkl.setSpacing(4)
        frow = W.QHBoxLayout()
        frow.setSpacing(6)
        self.mk_filter = W.QLineEdit(placeholderText="Search markups", maximumWidth=240)
        self.mk_filter.addAction(tool_icon("search"), W.QLineEdit.LeadingPosition)
        self.mk_filter_clear = self.mk_filter.addAction(tool_icon("close"), W.QLineEdit.TrailingPosition)
        self.mk_filter_clear.setToolTip("Clear the search")
        self.mk_filter_clear.setVisible(False)
        self.mk_filter_clear.triggered.connect(self.mk_filter.clear)
        self.mk_filter.textChanged.connect(lambda t: self.mk_filter_clear.setVisible(bool(t)))
        self.mk_status = W.QComboBox()
        self.mk_status.addItems(["Any status"] + [s or "(none)" for s in STATUSES])
        self.totals = ElidedLabel()
        self.totals.setProperty("role", "muted")
        frow.addWidget(self.mk_filter, 1)
        frow.addWidget(self.mk_status)
        frow.addWidget(self.totals, 3)
        mkl.addLayout(frow)
        self.mk_table = W.QTableWidget(0, 7, selectionBehavior=W.QAbstractItemView.SelectRows,
                                       editTriggers=W.QAbstractItemView.NoEditTriggers, sortingEnabled=True)
        self.mk_table.setHorizontalHeaderLabels(["Page", "Subject", "Type", "Author", "Status", "Comment", "Value"])
        self.mk_table.horizontalHeader().setStretchLastSection(True)
        vh = self.mk_table.verticalHeader()
        vh.hide()
        vh.setMinimumSectionSize(ROW_PX)         # the header's own style asks for a little more than a row
        vh.setDefaultSectionSize(ROW_PX)
        self.mk_table.horizontalHeader().setSectionResizeMode(W.QHeaderView.Interactive)   # the user can widen a column
        self.mk_table.setWordWrap(False)
        self.mk_table.setTextElideMode(QtCore.Qt.ElideRight)
        self.mk_table.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        self.mk_table.customContextMenuRequested.connect(self._table_menu)
        self.mk_table.itemSelectionChanged.connect(self._table_select)
        hh = self.mk_table.horizontalHeader()
        hh.setContextMenuPolicy(QtCore.Qt.CustomContextMenu)
        hh.customContextMenuRequested.connect(self._header_menu)
        hh.setToolTip("Right-click to add or remove a column")
        # rebuild once typing pauses, not on every keystroke; Enter applies the filter at once
        self.mk_filter_timer = QtCore.QTimer(self, singleShot=True, interval=200)
        self.mk_filter_timer.timeout.connect(self.refresh_markups)
        self.mk_filter.textChanged.connect(lambda _t: self.mk_filter_timer.start())
        self.mk_filter.returnPressed.connect(self.refresh_markups)
        self.mk_status.currentIndexChanged.connect(self.refresh_markups)
        mkl.addWidget(self.mk_table)
        self.bottom_panels.add(mkw, "Markups List", "Note")
        self._list_stale = self._meas_stale = False    # refresh_markups skipped a hidden part: fill it when shown
        for area in (self.bottom_panels, self.right_panels):
            area.changed.connect(self._refresh_markups_if_stale)

    def _markups_list_shown(self):
        return self.bottom_panels.shown("Markups List")

    def _measurements_shown(self):
        return self.right_panels.shown("Measurements")

    def refresh_markups(self):
        """Fill the Markups List with its totals line, and the Measurements table. A part that is not shown is
        cleared and skipped, and filled when it is shown again."""
        self.mk_filter_timer.stop()
        self._list_stale = self._meas_stale = True
        self._refresh_markups_if_stale()

    def _refresh_markups_if_stale(self, *_):
        """Bring each stale part up to date: fill it if it is shown, else clear it. A part that is current is left
        alone, so showing the Measurements tab keeps the Markups List and its selection."""
        d, measured = self.doc, None
        if self._list_stale:
            shown = self._markups_list_shown()
            self._list_stale = not shown
            measured = self._fill_markups_list(d if shown else None)
        if self._meas_stale:
            shown = self._measurements_shown()
            self._meas_stale = not shown
            self.meas_table.setRowCount(0)
            if d and shown:
                measured = measured if measured is not None else d.measured()
                for k, ((subj, kind, unit), (n, tot)) in enumerate(sorted(d.takeoff_by_subject(measured).items())):
                    self.meas_table.insertRow(k)
                    for c, v in enumerate((subj, str(n), d.fmt(kind, tot, unit).split(" ")[0], unit_label(kind, unit))):
                        self.meas_table.setItem(k, c, W.QTableWidgetItem(v))
        self._rebuild_custom_fields()

    def _fill_markups_list(self, d):
        """Rebuild the Markups List and its totals line from document `d` (None: leave them empty).
        Returns the measured markups it used, or None."""
        self._rows = []
        t = self.mk_table
        t.setSortingEnabled(False)
        t.setRowCount(0)
        self.totals.setText("")
        cols = self.doc.columns if self.doc else []
        t.setColumnCount(7 + len(cols))
        t.setHorizontalHeaderLabels(["Page", "Subject", "Type", "Author", "Status", "Comment", "Value"] + [c["name"] for c in cols])
        if not getattr(self, "_mk_widths_set", False):
            for col, width in enumerate((60, 140, 90, 90, 90, 260, 100)):
                t.setColumnWidth(col, width)
            self._mk_widths_set = True
        if not d:
            t.setSortingEnabled(True)
            return None
        measured = d.measured()
        q, st = self.mk_filter.text().lower(), self.mk_status.currentIndex()
        for m, r in measured:
            status = m.status
            if st and STATUSES[st - 1] != status:
                continue
            val = d.fmt(*r) if r else ""
            cv = m.custom()
            row = [str(m.page_no + 1), m.subject, m.kind, m.author, status, m.comment, val] \
                + [custom_text(cv.get(c["name"])) for c in cols]
            if q and q not in " ".join(row).lower():
                continue
            i = t.rowCount()
            t.insertRow(i)
            for c, txt in enumerate(row):
                it = W.QTableWidgetItem(txt)
                it.setToolTip(txt)                 # the full text, when the column is too narrow
                if c == 0:
                    it.setData(QtCore.Qt.UserRole, len(self._rows))
                    it.setData(QtCore.Qt.DisplayRole, int(txt))
                t.setItem(i, c, it)
            self._rows.append(m)
        t.setSortingEnabled(True)
        lines = [f"{k.title()}: {d.fmt(k, v, u)}" for (k, u), v in sorted(d.takeoff(measured).items())]
        self.totals.setText("Totals — " + ("; ".join(lines) if lines else "no measurements yet"))
        return measured

    def _table_select(self):
        rows = self.mk_table.selectionModel().selectedRows()
        if rows and self.cv:
            idx = self.mk_table.item(rows[0].row(), 0).data(QtCore.Qt.UserRole)
            m = self._rows[idx]
            self.cv.select(m)
            self.cv.goto_page(m.page_no, max(0, m.rect.y0 - 80))
