"""The status bar."""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets as W

from ..canvas import PX_PER_PT


class StatusBarMixin:
    """Mixed into Main: the status bar."""

    def _build_statusbar(self):
        sb = self.statusBar()
        self.lbl_scale, self.lbl_page, self.lbl_zoom = W.QLabel(), W.QLabel(), W.QLabel()
        for lbl in (self.lbl_scale, self.lbl_page, self.lbl_zoom):
            sb.addPermanentWidget(lbl)
        self.restricted_notice = W.QPushButton("This PDF restricts editing")
        self.restricted_notice.setFlat(True)
        self.restricted_notice.setCursor(QtCore.Qt.PointingHandCursor)
        self.restricted_notice.setObjectName("restrictedNotice")
        self.restricted_notice.setToolTip("The author of this PDF does not allow markups or changes. You can still add "
                                          "them, but Save asks for a new file name, so the original stays as issued. "
                                          "The copy keeps the same restrictions. Click to enter the owner password.")
        self.restricted_notice.clicked.connect(self.enter_owner_password)
        self.restricted_notice.hide()
        sb.addPermanentWidget(self.restricted_notice)

    def _update_status_widgets(self):
        cv = self.cv
        restricted = bool(cv) and cv.doc.restricted
        self.restricted_notice.setVisible(restricted)
        self.act_owner_password.setEnabled(restricted)
        if not cv:
            for lbl in (self.lbl_scale, self.lbl_page, self.lbl_zoom):
                lbl.setText("")
            return
        d, p = cv.doc, cv.current_page()
        sc = d.scale_for(p)
        self.lbl_scale.setText(f"Scale: 1 in = {sc.unit_per_pt * 72:.4g} {sc.unit}" + (" (viewports on page)" if any(v[0] == p for v in d.viewports) else ""))
        self.lbl_page.setText(f"Page {p + 1} of {d.page_count}")
        pct = round(cv.zoom / PX_PER_PT * 100)
        self.lbl_zoom.setText(f"{pct}%")
        self.zoom_box.blockSignals(True)
        self.zoom_box.setCurrentText(f"{pct}%")
        self.zoom_box.blockSignals(False)
        self.page_spin.blockSignals(True)
        self.page_spin.setMaximum(max(1, d.page_count))
        self.page_spin.setValue(p + 1)
        self.page_spin.blockSignals(False)
        self.page_lbl.setText(f" / {d.page_count} ")
        sh = d.scale_for(p)
        self.scale_lbl.setText(f"<b>Page {p + 1}</b><br>1 in on paper = {sh.unit_per_pt * 72:.4g} {sh.unit}<br>"
                               f"Default: 1 in = {d.default_scale.unit_per_pt * 72:.4g} {d.default_scale.unit}<br>"
                               f"Viewports on this page: {sum(1 for v in d.viewports if v[0] == p)}")
