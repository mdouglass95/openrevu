"""The Tool Chest panel."""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets as W

from ...icons import tool_icon
from ...toolchest import ToolChest
from ..tools import LABELS, STAMPS, TOOL_GROUPS


class ToolChestPanelMixin:
    """Mixed into Main: the Tool Chest panel."""

    def _build_chest_panel(self):
        self.chest = ToolChest()
        self.chest_tree = W.QTreeWidget(headerHidden=True, iconSize=QtCore.QSize(20, 20))
        self.chest_tree.itemClicked.connect(self._chest_clicked)
        cw = W.QWidget()
        cl = W.QVBoxLayout(cw)
        cl.addWidget(self.chest_tree)
        row = W.QHBoxLayout()
        for text, icon, tip, fn in (("Add selected", "add", "Save the selected markup as a tool", self.chest_add),
                                    ("Remove", "delete", "Remove the selected tool from My Tools", self.chest_remove)):
            b = W.QPushButton(tool_icon(icon), text)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, f=fn: f())
            row.addWidget(b)
        cl.addLayout(row)
        self.panels.add(cw, "Tool Chest", "toolchest", QtCore.Qt.RightDockWidgetArea)
        self._refresh_chest()

    def _refresh_chest(self):
        self.chest_tree.clear()
        sets = dict(TOOL_GROUPS)
        for title, names in sets.items():
            top = W.QTreeWidgetItem([title])
            top.setFlags(QtCore.Qt.ItemIsEnabled)
            f = top.font(0)
            f.setBold(True)
            top.setFont(0, f)
            self.chest_tree.addTopLevelItem(top)
            for n in names:
                it = W.QTreeWidgetItem([LABELS.get(n, n)])
                it.setIcon(0, tool_icon(n))
                it.setData(0, QtCore.Qt.UserRole, ("tool", n))
                top.addChild(it)
            top.setExpanded(title in ("Shapes", "Measure"))
        stamps = W.QTreeWidgetItem(["Stamps"])
        stamps.setFlags(QtCore.Qt.ItemIsEnabled)
        sf = stamps.font(0); sf.setBold(True); stamps.setFont(0, sf)
        self.chest_tree.addTopLevelItem(stamps)
        for s in STAMPS:
            it = W.QTreeWidgetItem([s])
            it.setIcon(0, tool_icon("Stamp"))
            it.setData(0, QtCore.Qt.UserRole, ("stamp", s))
            stamps.addChild(it)
        mine = W.QTreeWidgetItem(["My Tools"])
        mine.setFlags(QtCore.Qt.ItemIsEnabled)
        mf = mine.font(0); mf.setBold(True); mine.setFont(0, mf)
        self.chest_tree.addTopLevelItem(mine)
        for name in sorted(self.chest.items):
            it = W.QTreeWidgetItem([name])
            it.setData(0, QtCore.Qt.UserRole, ("saved", name))
            mine.addChild(it)
        mine.setExpanded(True)
        self.chest_my = mine

    def _chest_clicked(self, item, _col=0):
        data = item.data(0, QtCore.Qt.UserRole)
        if not data:
            item.setExpanded(not item.isExpanded())
            return
        kind, value = data
        if kind == "tool":
            self.set_tool(value)
        elif kind == "stamp":
            self.w_stamp.setCurrentText(value)
            self.set_tool("Stamp")
        elif kind == "saved":
            self._arm_chest(value)

    def chest_add(self):
        m = self._selected()
        if m is None:
            return self.statusBar().showMessage("Select a markup first.")
        if not m.can_copy:
            return self.statusBar().showMessage(f"A {m.subject or m.kind} markup cannot be saved as a tool. Shapes, lines, pens and text boxes can.")
        n, ok = W.QInputDialog.getText(self, "Tool Chest", "Name:", text=m.subject)
        if ok and n:
            self.chest.add(n, m)
            self._refresh_chest()
            self.show_panel("Tool Chest")

    def import_btx(self):
        p, _ = W.QFileDialog.getOpenFileName(self, "Bluebeam tool set", "", "Bluebeam tool sets (*.btx);;All files (*)")
        if not p:
            return
        try:
            res = self.chest.import_btx(p)
        except (ValueError, OSError) as e:
            return W.QMessageBox.warning(self, "Import tool set", str(e))
        self._refresh_chest()
        self.show_panel("Tool Chest")
        box = W.QMessageBox(self)
        box.setWindowTitle("Import tool set")
        box.setIcon(W.QMessageBox.Information if res.imported else W.QMessageBox.Warning)
        box.setText(res.summary())
        if res.skipped:
            box.setInformativeText("Some tools could not be imported. Press Show Details to see why.")
            box.setDetailedText("\n".join(f"{n}: {why}" for n, why in res.skipped))
        box.exec_()

    def chest_remove(self):
        it = self.chest_tree.currentItem()
        data = it.data(0, QtCore.Qt.UserRole) if it else None
        if data and data[0] == "saved":
            self.chest.remove(data[1])
            self._refresh_chest()
        else:
            self.statusBar().showMessage("Select one of your own tools under My Tools.")

    def _arm_chest(self, name):
        if not self.cv:
            return

        def place(pno, pt):
            self.cv.tool_chest_item = None
            self._run(self.chest.place, self.doc, name, pno, pt)

        self.cv.tool_chest_item = place
        self.statusBar().showMessage(f"Click on the page to place '{name}'.")
