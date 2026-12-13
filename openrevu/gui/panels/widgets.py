"""Small widgets the panels share: a muted label, the label/value grid, a folding section and an eliding label."""
from __future__ import annotations

from PyQt5 import QtCore, QtGui, QtWidgets as W


def muted(widget: W.QWidget) -> W.QWidget:
    """Give a label the muted text colour of the theme (QLabel[role="muted"]). The one way a label becomes muted."""
    widget.setProperty("role", "muted")
    return widget


def muted_label(text: str) -> W.QLabel:
    return muted(W.QLabel(text))


def compact_form() -> W.QFormLayout:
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


class ElidedLabel(W.QLabel):
    """A label that gives up its width before it gives up the layout, and shows the full text as its tooltip."""

    def __init__(self, alignment=QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter):
        super().__init__()
        self.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Preferred)
        self.setAlignment(alignment)

    def setText(self, text):
        super().setText(text)
        self.setToolTip(text)

    def shown_text(self) -> str:
        """The text as drawn: cut off with … when it does not fit."""
        return self.fontMetrics().elidedText(self.text(), QtCore.Qt.ElideRight, self.contentsRect().width())

    def paintEvent(self, _ev):
        p = QtGui.QPainter(self)
        p.setPen(self.palette().color(QtGui.QPalette.WindowText))
        p.drawText(self.contentsRect(), int(self.alignment()), self.shown_text())
