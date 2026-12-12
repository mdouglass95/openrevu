"""The page shown when no document is open."""
from __future__ import annotations

import os

from PyQt5 import QtCore, QtWidgets as W

from ..icons import tool_icon
from .prefs import Prefs


class StartPage(W.QWidget):
    """Shown when no document is open (like the Revu dashboard)."""
    open_requested = QtCore.pyqtSignal()
    images_requested = QtCore.pyqtSignal()
    file_requested = QtCore.pyqtSignal(str)

    def __init__(self, prefs: Prefs):
        super().__init__()
        self.prefs = prefs
        outer = W.QHBoxLayout(self)
        outer.addStretch(1)
        col = W.QVBoxLayout()
        col.setSpacing(14)
        title = W.QLabel("OpenRevu")
        title.setObjectName("startTitle")
        sub = W.QLabel("Mark up, measure, and review PDF drawings.")
        sub.setObjectName("startSub")
        col.addStretch(1)
        col.addWidget(title)
        col.addWidget(sub)
        row = W.QHBoxLayout()
        self.btn_open = W.QPushButton(tool_icon("open"), " Open PDF…")
        self.btn_images = W.QPushButton(tool_icon("images"), " New from images…")
        for b in (self.btn_open, self.btn_images):
            b.setMinimumHeight(40)
            b.setObjectName("startAction")
            row.addWidget(b)
        row.addStretch(1)
        col.addLayout(row)
        col.addWidget(W.QLabel("<b>Recent files</b>"))
        self.recent = W.QListWidget()
        self.recent.setMinimumWidth(520)
        self.recent.setMaximumHeight(210)
        col.addWidget(self.recent)
        tips = W.QLabel(
            "<b>Quick start</b><br>"
            "1. Open a PDF.<br>"
            "2. Pick a tool in the toolbar, or in the Tool Chest panel.<br>"
            "3. Click or drag on the page.<br>"
            "4. To measure: pick <i>Calibrate</i>, drag across a known dimension, then pick a measure tool.<br>"
            "<br><b>Keys</b>: V select · H pan · R rectangle · C cloud · T text · M length · F room fill · "
            "Ctrl+Z undo · Ctrl+F search")
        tips.setObjectName("startTips")
        tips.setWordWrap(True)
        col.addWidget(tips)
        col.addStretch(2)
        outer.addLayout(col)
        outer.addStretch(1)
        self.btn_open.clicked.connect(self.open_requested)
        self.btn_images.clicked.connect(self.images_requested)
        self.recent.itemActivated.connect(lambda it: self.file_requested.emit(it.data(QtCore.Qt.UserRole)))
        self.refresh()

    def refresh(self):
        self.recent.clear()
        for p in self.prefs.recent():
            it = W.QListWidgetItem(f"{os.path.basename(p)}    —    {os.path.dirname(p)}")
            it.setData(QtCore.Qt.UserRole, p)
            self.recent.addItem(it)
        if not self.recent.count():
            it = W.QListWidgetItem("No recent files")
            it.setFlags(QtCore.Qt.NoItemFlags)
            self.recent.addItem(it)
