"""The Sheets panel."""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets as W

from ...icons import tool_icon


class SheetsPanelMixin:
    """Mixed into Main: the Sheets panel."""

    def _build_sheets_panel(self):
        shw = W.QWidget()
        shl = W.QVBoxLayout(shw)
        self.sheets_table = W.QTableWidget(0, 5)
        self.sheets_table.setHorizontalHeaderLabels(["Page", "Sheet", "Title", "Discipline", "Rev"])
        self.sheets_table.verticalHeader().hide()
        self.sheets_table.horizontalHeader().setStretchLastSection(True)
        self.sheets_table.setSelectionBehavior(W.QAbstractItemView.SelectRows)
        self.sheets_table.setSelectionMode(W.QAbstractItemView.ExtendedSelection)
        self.sheets_table.setToolTip("Double-click Sheet, Title, or Discipline to edit. Click a row to go to the page.")
        self.sheets_table.itemChanged.connect(self._sheet_edited)
        self.sheets_table.itemSelectionChanged.connect(self._sheet_selected)
        shl.addWidget(self.sheets_table)
        srow = W.QHBoxLayout()
        for text, icon, tip, fn in (("Detect", "auto", "Find the sheet numbers and titles", self.detect_sheets),
                                    ("Revision", "add", "Add a revision to the selected sheets", self.add_revision_dialog),
                                    ("Index", "sheets", "Insert a sheet index page with links", self.insert_index_page),
                                    ("Slip", "open", "Replace sheets with a new version and keep the markups", self.slip_sheet_dialog)):
            b = W.QPushButton(tool_icon(icon), text)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, f=fn: f())
            srow.addWidget(b)
        shl.addLayout(srow)
        bexp = W.QPushButton("Export sheet list (CSV)…")
        bexp.clicked.connect(self.export_sheet_csv)
        shl.addWidget(bexp)
        self._add_panel(self.left_tabs, shw, "Sheets", "sheets")

    def refresh_sheets(self):
        """Fill the Sheets table. This reads text from every page, so it runs only while the panel is visible."""
        if self.panel_name(self.left_tabs, self.left_tabs.currentIndex()) != "Sheets" or self.left_dock.isHidden():
            return
        t = self.sheets_table
        if not getattr(self, "_sheets_widened", False):       # the table needs more room than the other panels
            self._sheets_widened = True
            if self.left_dock.width() < 390:
                self.resizeDocks([self.left_dock], [400], QtCore.Qt.Horizontal)
        keep = set(self.sheets_selected_pages())
        t.blockSignals(True)
        t.setRowCount(0)
        d = self.doc
        for r in (d.sheet_table() if d else []):
            i = t.rowCount()
            t.insertRow(i)
            info = d.sheet_info(r["page"] - 1, detect=False)
            vals = [str(r["page"]), r["number"], r["title"], r["discipline"], r["revision"]]
            for c, v in enumerate(vals):
                it = W.QTableWidgetItem(v)
                if c in (0, 4):
                    it.setFlags(it.flags() & ~QtCore.Qt.ItemIsEditable)
                if c in (1, 2, 3):
                    it.setToolTip(v)                  # the full text, when the column is narrow
                if c == 4 and info["revisions"]:
                    it.setToolTip("\n".join(f"{x['rev']}  {x['date']}  {x['description']}" for x in info["revisions"]))
                t.setItem(i, c, it)
            if r["page"] - 1 in keep:  # selectRow would drop the earlier rows, so add each row to the selection
                t.selectionModel().select(t.model().index(i, 0), QtCore.QItemSelectionModel.Select | QtCore.QItemSelectionModel.Rows)
        t.blockSignals(False)
        if not getattr(self, "_sheet_widths_set", False):
            hh = t.horizontalHeader()
            hh.setSectionResizeMode(W.QHeaderView.Interactive)
            hh.setSectionResizeMode(2, W.QHeaderView.Stretch)    # the title takes the room that is left, so no scrolling
            hh.setStretchLastSection(False)
            for col, width in ((0, 40), (1, 66), (3, 96), (4, 40)):
                t.setColumnWidth(col, width)
            self._sheet_widths_set = True

    def sheets_selected_pages(self) -> list[int]:
        return sorted({int(self.sheets_table.item(i.row(), 0).text()) - 1 for i in self.sheets_table.selectedIndexes()})

    def _sheet_selected(self):
        pages = self.sheets_selected_pages()
        if pages and self.cv:
            self.cv.goto_page(pages[0])

    def _sheet_edited(self, item):
        if not self.cv or item.column() not in (1, 2, 3):
            return
        pno = int(self.sheets_table.item(item.row(), 0).text()) - 1
        field = ("number", "title", "discipline")[item.column() - 1]
        self._run(self.doc.set_sheet, pno, **{field: item.text()})
        self.refresh_sheets()              # also puts the old value back when the edit was rejected (a duplicate number)

    def export_sheet_csv(self):
        if self._need_doc():
            p, _ = W.QFileDialog.getSaveFileName(self, "Export sheet list", "sheets.csv", "CSV (*.csv)")
            if p:
                self._run(self.doc.export_sheet_index_csv, p)
