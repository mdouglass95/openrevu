"""The status bar."""
from __future__ import annotations

from PyQt5 import QtCore, QtWidgets as W

from ..canvas import PX_PER_PT
from .panels.widgets import ElidedLabel


class StatusBarMixin:
    """Mixed into Main: the status bar."""

    def _build_statusbar(self):
        sb = self.statusBar()
        # The bottom access bar sits at the left end of the row. Qt hides every ordinary item while a message shows,
        # and draws the message at the left. A permanent item that takes the whole row leaves it no room, so the
        # message is shown in a label beside the bar instead (messageChanged also carries menu hints).
        self.status_message = ElidedLabel(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
        lead = W.QWidget()
        row = W.QHBoxLayout(lead)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self.access_bars.bars[QtCore.Qt.BottomDockWidgetArea])
        row.addWidget(self.status_message, 1)
        sb.addPermanentWidget(lead, 1)
        sb.messageChanged.connect(self.status_message.setText)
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
        self._sync_nav(pct, p, d.page_count)
        sh = d.scale_for(p)
        self.scale_lbl.setText(f"<b>Page {p + 1}</b><br>1 in on paper = {sh.unit_per_pt * 72:.4g} {sh.unit}<br>"
                               f"Default: 1 in = {d.default_scale.unit_per_pt * 72:.4g} {d.default_scale.unit}<br>"
                               f"Viewports on this page: {sum(1 for v in d.viewports if v[0] == p)}")
