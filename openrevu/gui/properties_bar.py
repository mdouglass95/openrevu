"""The Properties toolbar: colour swatches, width, opacity and per-tool options."""
from __future__ import annotations

from PyQt5 import QtCore, QtGui, QtWidgets as W

from ..icons import tool_icon
from .tools import STAMPS


class PropertiesBarMixin:
    """Mixed into Main: the Properties toolbar."""

    def _build_properties_bar(self):
        self.color = (1.0, 0.0, 0.0)       # for new markups
        self.fill_color = None
        pt = self.addToolBar("Properties")
        self.props_bar = pt
        pt.setObjectName("PropertiesBar")
        pt.setMovable(False)
        self._icon_label(pt, "line-colour", "Line colour")
        self.btn_stroke = W.QToolButton(objectName="swatch")
        self.btn_stroke.setFixedSize(34, 22)
        self.btn_stroke.setToolTip("Line colour (applies to the selected markup, or to new markups)")
        self.btn_stroke.clicked.connect(self.pick_stroke)
        pt.addWidget(self.btn_stroke)
        self._icon_label(pt, "fill-colour", "Fill colour")
        self.btn_fill = W.QToolButton(objectName="swatch")
        self.btn_fill.setFixedSize(34, 22)
        self.btn_fill.setPopupMode(W.QToolButton.InstantPopup)
        fm = W.QMenu(self.btn_fill)
        fm.addAction("No fill", lambda: self._set_fill(None))
        fm.addAction("Choose colour…", self.pick_fill)
        self.btn_fill.setMenu(fm)
        self.btn_fill.setToolTip("Fill colour for rectangles, ellipses, and the selected markup")
        pt.addWidget(self.btn_fill)
        self.w_width = W.QDoubleSpinBox(minimum=0.25, maximum=40, singleStep=0.5, value=1.5, prefix="Width ")
        self.w_opacity = W.QDoubleSpinBox(minimum=0.05, maximum=1, singleStep=0.05, value=1.0, prefix="Opacity ")
        for w in (self.w_width, self.w_opacity):
            w.setKeyboardTracking(False)
            pt.addWidget(w)
        self.w_width.valueChanged.connect(lambda v: self._set_numeric("width", v))
        self.w_opacity.valueChanged.connect(lambda v: self._set_numeric("opacity", v))
        pt.addSeparator()
        self.act_keep = pt.addAction(tool_icon("keep"), "Keep tool")
        self.act_keep.setCheckable(True)
        self.act_keep.setToolTip("Keep the tool selected after you place a markup.\nOff: the tool returns to Select, so you can adjust the markup.")
        pt.addSeparator()
        # tool options, shown only when relevant
        self.opt_stamp_lbl = W.QLabel(" Stamp ")
        self.w_stamp = W.QComboBox(editable=True)
        self.w_stamp.addItems(STAMPS)
        self.opt_group_lbl = W.QLabel(" Count group ")
        self.w_group = W.QLineEdit("Count")
        self.w_group.setMaximumWidth(120)
        self.w_depth = W.QDoubleSpinBox(minimum=0.001, maximum=1e6, value=1.0, decimals=3, prefix="Depth ")
        self.opt_widgets = {"Stamp": [pt.addWidget(self.opt_stamp_lbl), pt.addWidget(self.w_stamp)],
                            "Count": [pt.addWidget(self.opt_group_lbl), pt.addWidget(self.w_group)],
                            "Volume": [pt.addWidget(self.w_depth)]}
        self.w_stamp.currentTextChanged.connect(lambda t: self._each_canvas("stamp_text", t))
        self.w_group.textChanged.connect(lambda t: self._each_canvas("count_group", t))
        self.w_depth.valueChanged.connect(lambda v: self._each_canvas("depth", v))
        self._paint_swatch(self.btn_stroke, self.color)
        self._paint_swatch(self.btn_fill, None)
        self._show_tool_options("Select")

    def _icon_label(self, bar, icon_name, tip):
        """A theme-coloured glyph in front of a control on `bar`."""
        lbl = _GlyphLabel(icon_name)
        lbl.setToolTip(tip)
        bar.addWidget(lbl)
        return lbl

    def _bar_for_document(self, has_doc: bool):
        self.props_bar.setEnabled(has_doc)       # nothing to edit on the start page

    def _sync_props_bar(self, m):
        """Show markup `m`'s colours, width and opacity, or with None the defaults for new markups."""
        for w in (self.w_width, self.w_opacity):
            w.blockSignals(True)
        try:
            if m is None:
                self._paint_swatch(self.btn_stroke, self.color)
                self._paint_swatch(self.btn_fill, self.fill_color)
                self.w_width.setValue(self.cv.width if self.cv else 1.5)
                self.w_opacity.setValue(self.cv.opacity if self.cv else 1.0)
            else:
                colors = m.annot.colors
                if colors.get("stroke"):
                    self._paint_swatch(self.btn_stroke, tuple(colors["stroke"]))
                self._paint_swatch(self.btn_fill, tuple(colors["fill"]) if colors.get("fill") else None)
                self.w_width.setValue(m.annot.border.get("width", 1) or 1)
                self.w_opacity.setValue(m.annot.opacity if m.annot.opacity >= 0 else 1)
        finally:
            for w in (self.w_width, self.w_opacity):
                w.blockSignals(False)

    def _give_canvas_the_bar_settings(self, cv):
        """A new canvas draws with what the Properties toolbar shows."""
        cv.color, cv.fill, cv.width, cv.opacity = self.color, self.fill_color, self.w_width.value(), self.w_opacity.value()
        cv.stamp_text, cv.count_group, cv.depth = self.w_stamp.currentText(), self.w_group.text(), self.w_depth.value()

    @staticmethod
    def _paint_swatch(btn, rgb):
        """Fill a swatch with a markup colour. The border and the empty look come from the theme (QToolButton#swatch)."""
        if rgb is None:
            btn.setStyleSheet("")
            btn.setText("∅")
        else:
            btn.setText("")
            btn.setStyleSheet("background-color: rgb(%d,%d,%d);" % tuple(int(v * 255) for v in rgb))

    def _show_tool_options(self, tool: str):
        for key, acts in self.opt_widgets.items():
            for a in acts:
                a.setVisible(key == tool)

    def _each_canvas(self, attr, value):
        for cv in self._canvases():
            setattr(cv, attr, value)

    def pick_stroke(self):
        c = W.QColorDialog.getColor(QtGui.QColor(*[int(v * 255) for v in self.color]), self)
        if c.isValid():
            self._set_stroke((c.redF(), c.greenF(), c.blueF()))

    def pick_fill(self):
        c = W.QColorDialog.getColor(parent=self)
        if c.isValid():
            self._set_fill((c.redF(), c.greenF(), c.blueF()))

    def _set_stroke(self, rgb):
        """Selected markup if there is one, otherwise the default for new markups."""
        if self._selected() is not None:
            self._prop(lambda m: m.set_colors(stroke=rgb))
        else:
            self.color = rgb
            self._each_canvas("color", rgb)
        self._paint_swatch(self.btn_stroke, rgb)

    def _set_fill(self, rgb):
        if self._selected() is not None:
            if rgb is not None:
                self._prop(lambda m: m.set_colors(fill=rgb))
        else:
            self.fill_color = rgb
            self._each_canvas("fill", rgb)
        self._paint_swatch(self.btn_fill, rgb)

    def _set_numeric(self, attr, value):
        m = self._selected()
        if m is not None:
            self._prop((lambda m: m.set_width(value)) if attr == "width" else (lambda m: m.set_opacity(value)))
        else:
            self._each_canvas(attr, value)


class _GlyphLabel(W.QLabel):
    """An 18 px theme-coloured glyph that names the control after it. A label, not a button: it does nothing."""

    def __init__(self, icon_name: str):
        super().__init__()
        self._icon_name = icon_name
        self.setContentsMargins(6, 0, 2, 0)
        self._draw()

    def _draw(self):
        self.setPixmap(tool_icon(self._icon_name).pixmap(18, 18))

    def changeEvent(self, ev):
        if ev.type() == QtCore.QEvent.StyleChange:      # app.setStyleSheet() on a theme switch
            self._draw()
        super().changeEvent(ev)
