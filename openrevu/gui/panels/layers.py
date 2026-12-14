"""The Layers panel."""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets as W


class LayersPanelMixin:
    """Mixed into Main: the Layers panel."""

    def _build_layers_panel(self):
        lw = W.QWidget()
        ll = W.QVBoxLayout(lw)
        self.layer_list = W.QListWidget()
        self.layer_list.itemChanged.connect(self._layer_toggled)
        ll.addWidget(W.QLabel("Tick a layer to show it."))
        ll.addWidget(self.layer_list)
        self.panels.add(lw, "Layers", "layers", QtCore.Qt.LeftDockWidgetArea)

    def refresh_layers(self):
        self.layer_list.blockSignals(True)
        self.layer_list.clear()
        d = self.doc
        layers = d.layers() if d else []
        if d and not layers:
            it = W.QListWidgetItem("This PDF has no layers.")
            it.setFlags(QtCore.Qt.NoItemFlags)
            self.layer_list.addItem(it)
        for l in layers:
            it = W.QListWidgetItem(l["text"] or f"Layer {l['number']}")
            it.setFlags(QtCore.Qt.ItemIsEnabled | QtCore.Qt.ItemIsUserCheckable)
            it.setCheckState(QtCore.Qt.Checked if l["on"] else QtCore.Qt.Unchecked)
            it.setData(QtCore.Qt.UserRole, l["number"])
            self.layer_list.addItem(it)
        self.layer_list.blockSignals(False)

    def _layer_toggled(self, item):
        if self.cv and item.data(QtCore.Qt.UserRole) is not None:
            on = item.checkState() == QtCore.Qt.Checked
            self._run(self.doc.set_layer, item.data(QtCore.Qt.UserRole), on, structural=True)
