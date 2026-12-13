"""The Properties toolbar. It has two modes, picked by one function from the open document, the selection and the active tool."""
from __future__ import annotations

from enum import Enum

from PyQt5 import QtCore, QtGui, QtWidgets as W

from .. import theme
from ..icons import tool_icon
from .tools import STAMPS

Rgb = tuple[float, float, float]      # 0-1 per channel, as the core stores it

# Tools that place no markup: with one of these active and nothing selected, the bar names the document.
NO_MARKUP_TOOLS = {"Select", "Pan", "Snapshot", "CopyText"}
STANDARD_COLORS: list[Rgb] = [(1.0, 0.0, 0.0), (1.0, 0.5, 0.0), (1.0, 0.85, 0.0), (0.0, 0.7, 0.2), (0.0, 0.75, 0.85),
                              (0.0, 0.3, 1.0), (0.5, 0.2, 0.8), (1.0, 0.2, 0.7), (0.0, 0.0, 0.0), (0.5, 0.5, 0.5),
                              (0.8, 0.8, 0.8), (1.0, 1.0, 1.0)]
RECENT_COLORS = 8
PALETTE_COLUMNS = 6


class BarMode(Enum):
    DOCUMENT = "document"          # file name and page count
    PROPERTIES = "properties"      # the selected markup's, or the active tool's, line, fill, width and opacity


def bar_mode(has_doc: bool, selected, tool: str | None) -> BarMode:
    if has_doc and (selected is not None or tool not in NO_MARKUP_TOOLS):
        return BarMode.PROPERTIES
    return BarMode.DOCUMENT


def _qcolor(rgb: Rgb) -> QtGui.QColor:
    return QtGui.QColor(*[round(v * 255) for v in rgb])


def _hex(rgb: Rgb) -> str:
    return _qcolor(rgb).name()


def _rgb(c: QtGui.QColor) -> Rgb:
    return (c.redF(), c.greenF(), c.blueF())


def _has_fill(m) -> bool:
    return bool(m.annot.colors.get("fill"))


class ColorButton(W.QToolButton):
    """A colour swatch with a chevron. Its menu offers standard and recent colours, `No fill` when `allow_none`, and `More colours…`."""

    chosen = QtCore.pyqtSignal(object)       # an Rgb, or None for `No fill`
    more_requested = QtCore.pyqtSignal()

    def __init__(self, recents, *, allow_none: bool):
        super().__init__()
        self.setObjectName("colourButton")
        self.allow_none = allow_none
        self._recents = recents              # callable: the recent colours, newest first
        self.rgb: Rgb | None = None
        self.setFixedSize(44, 22)
        self.setPopupMode(W.QToolButton.InstantPopup)
        self.setMenu(W.QMenu(self))
        self.menu().aboutToShow.connect(self._fill_menu)
        self._fill_menu()                    # also built now, so the menu is never empty before its first show

    def set_color(self, rgb: Rgb | None):
        self.rgb = rgb
        self.update()

    def _fill_menu(self):
        menu = self.menu()
        menu.clear()
        self._heading("Standard colours")
        menu.addAction(self._palette(STANDARD_COLORS))
        recents = list(self._recents())
        if recents:
            self._heading("Recent colours")
            menu.addAction(self._palette(recents))
        menu.addSeparator()
        if self.allow_none:
            menu.addAction("No fill", lambda: self.chosen.emit(None))
        menu.addAction("More colours…", self.more_requested.emit)

    def _heading(self, text: str):
        self.menu().addAction(text).setEnabled(False)       # not addSection(): a stylesheet-themed menu does not draw its text

    def _palette(self, colors) -> W.QWidgetAction:
        grid = W.QWidget()
        lay = W.QGridLayout(grid)
        lay.setContentsMargins(8, 2, 8, 2)
        lay.setSpacing(3)
        for i, rgb in enumerate(colors):
            chip = W.QToolButton()
            chip.setObjectName("colourChip")
            chip.setFixedSize(18, 18)
            chip.setToolTip(_hex(rgb))
            chip.setStyleSheet(f"background-color: {_hex(rgb)};")
            chip.clicked.connect(lambda _=False, c=rgb: self._pick(c))
            lay.addWidget(chip, i // PALETTE_COLUMNS, i % PALETTE_COLUMNS)
        act = W.QWidgetAction(self.menu())
        act.setDefaultWidget(grid)
        return act

    def _pick(self, rgb: Rgb):
        self.menu().close()
        self.chosen.emit(rgb)

    def paintEvent(self, ev):
        super().paintEvent(ev)                # hover background and the chevron come from the stylesheet
        t = theme.current()
        swatch = QtCore.QRect(0, 0, self.width() - 14, self.height() - 1)
        p = QtGui.QPainter(self)
        p.setPen(QtGui.QColor(t.border))
        if self.rgb is None:
            p.setBrush(QtGui.QColor(t.panel))
            p.drawRect(swatch)
            p.setRenderHint(QtGui.QPainter.Antialiasing)
            p.setPen(QtGui.QPen(QtGui.QColor(t.muted), 1.5))
            p.drawLine(swatch.left() + 3, swatch.bottom() - 3, swatch.right() - 3, swatch.top() + 3)
        else:
            p.setBrush(_qcolor(self.rgb))
            p.drawRect(swatch)
        p.end()


class PropertiesBarMixin:
    """Mixed into Main: the Properties toolbar."""

    def _build_properties_bar(self):
        self.color = (1.0, 0.0, 0.0)       # for new markups
        self.fill_color = None
        self.recent_colors: list[Rgb] = [_rgb(QtGui.QColor(h)) for h in self._saved_recent_hexes()]
        pt = self.addToolBar("Properties")
        self.props_bar = pt
        pt.setObjectName("PropertiesBar")
        pt.setMovable(False)
        # document mode
        self.lbl_doc_name = W.QLabel()
        self.lbl_doc_name.setObjectName("barDocName")
        self.lbl_doc_pages = W.QLabel()
        self.lbl_doc_pages.setProperty("role", "muted")
        # properties mode
        self.btn_stroke = ColorButton(lambda: self.recent_colors, allow_none=False)
        self.btn_stroke.setToolTip("Line colour (applies to the selected markup, or to new markups)")
        self.btn_stroke.chosen.connect(self._set_stroke)
        self.btn_stroke.more_requested.connect(self.pick_stroke)
        self.btn_fill = ColorButton(lambda: self.recent_colors, allow_none=True)
        self.btn_fill.setToolTip("Fill colour for rectangles, ellipses, and the selected markup")
        self.btn_fill.chosen.connect(self._set_fill)
        self.btn_fill.more_requested.connect(self.pick_fill)
        self.w_width = W.QDoubleSpinBox(minimum=0.25, maximum=40, singleStep=0.5, value=1.5, suffix=" pt")
        self.w_opacity = W.QSpinBox(minimum=0, maximum=100, singleStep=5, value=100, suffix="%")
        for w in (self.w_width, self.w_opacity):
            w.setKeyboardTracking(False)
        self.w_width.valueChanged.connect(lambda v: self._set_numeric("width", v))
        self.w_opacity.valueChanged.connect(lambda v: self._set_numeric("opacity", v / 100))
        self._bar_mode_actions = {
            BarMode.DOCUMENT: [pt.addWidget(self.lbl_doc_name), pt.addWidget(self.lbl_doc_pages)],
            BarMode.PROPERTIES: [pt.addWidget(W.QLabel("Line:")), pt.addWidget(self.btn_stroke),
                                 pt.addWidget(W.QLabel("Fill:")), pt.addWidget(self.btn_fill),
                                 pt.addWidget(W.QLabel("Width:")), pt.addWidget(self.w_width),
                                 pt.addWidget(W.QLabel("Opacity:")), pt.addWidget(self.w_opacity)],
        }
        # tool options, shown only when relevant
        self.opt_stamp_lbl = W.QLabel("Stamp:")
        self.w_stamp = W.QComboBox(editable=True)
        self.w_stamp.addItems(STAMPS)
        self.opt_group_lbl = W.QLabel("Count group:")
        self.w_group = W.QLineEdit("Count")
        self.w_group.setMaximumWidth(120)
        self.opt_depth_lbl = W.QLabel("Depth:")
        self.w_depth = W.QDoubleSpinBox(minimum=0.001, maximum=1e6, value=1.0, decimals=3)
        self.opt_widgets = {"Stamp": [pt.addWidget(self.opt_stamp_lbl), pt.addWidget(self.w_stamp)],
                            "Count": [pt.addWidget(self.opt_group_lbl), pt.addWidget(self.w_group)],
                            "Volume": [pt.addWidget(self.opt_depth_lbl), pt.addWidget(self.w_depth)]}
        self.w_stamp.currentTextChanged.connect(lambda t: self._each_canvas("stamp_text", t))
        self.w_group.textChanged.connect(lambda t: self._each_canvas("count_group", t))
        self.w_depth.valueChanged.connect(lambda v: self._each_canvas("depth", v))
        spacer = W.QWidget()
        spacer.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Preferred)
        pt.addWidget(spacer)
        self.act_keep = pt.addAction(tool_icon("keep"), "Keep tool")
        self.act_keep.setCheckable(True)
        self.act_keep.setToolTip("Keep the tool selected after you place a markup.\nOff: the tool returns to Select, so you can adjust the markup.")
        self._show_tool_options("Select")

    def _saved_recent_hexes(self) -> list[str]:
        v = self.prefs.get("recent_colors", [])
        return ([v] if isinstance(v, str) else list(v or []))[:RECENT_COLORS]

    def _bar_for_document(self, has_doc: bool):
        self.props_bar.setEnabled(has_doc)       # nothing to edit on the start page
        self._sync_props_bar()

    def _sync_props_bar(self):
        """Pick the bar's mode from the document, the selection and the tool, then fill it from the markup or the defaults."""
        cv = self.cv
        m = cv.selected if cv else None
        mode = bar_mode(cv is not None, m, cv.tool if cv else None)
        for md, actions in self._bar_mode_actions.items():
            for a in actions:
                a.setVisible(md is mode)
        self._show_document_info()
        self._show_properties(m)             # also while hidden: the fields must be right when a tool or a selection shows them

    def _show_document_info(self):
        d = self.doc
        name = self._title().lstrip("*") if d else ""
        self.lbl_doc_name.setText(self.lbl_doc_name.fontMetrics().elidedText(name, QtCore.Qt.ElideMiddle, 420))
        self.lbl_doc_name.setToolTip((d.path or "") if d else "")
        self.lbl_doc_pages.setText(f"{d.page_count} page{'' if d.page_count == 1 else 's'}" if d else "")

    def _show_properties(self, m):
        """Show markup `m`'s colours, width and opacity, or with None the defaults for new markups."""
        for w in (self.w_width, self.w_opacity):
            w.blockSignals(True)
        self.btn_stroke.setEnabled(m is None or m.kind != "FreeText")       # PyMuPDF takes no line or fill colour on text boxes
        self.btn_fill.setEnabled(m is None or m.kind != "FreeText")
        try:
            if m is None:
                self.btn_stroke.set_color(self.color)
                self.btn_fill.set_color(self.fill_color)
                self.w_width.setValue(self.cv.width if self.cv else 1.5)
                self.w_opacity.setValue(round((self.cv.opacity if self.cv else 1.0) * 100))
            else:
                colors = m.annot.colors
                self.btn_stroke.set_color(tuple(colors["stroke"]) if colors.get("stroke") else None)
                self.btn_fill.set_color(tuple(colors["fill"]) if _has_fill(m) else None)
                self.w_width.setValue(m.annot.border.get("width", 1) or 1)
                self.w_opacity.setValue(round((m.annot.opacity if m.annot.opacity >= 0 else 1) * 100))
        finally:
            for w in (self.w_width, self.w_opacity):
                w.blockSignals(False)

    def _give_canvas_the_bar_settings(self, cv):
        """A new canvas draws with what the Properties toolbar shows."""
        cv.color, cv.fill, cv.width, cv.opacity = self.color, self.fill_color, self.w_width.value(), self.w_opacity.value() / 100
        cv.stamp_text, cv.count_group, cv.depth = self.w_stamp.currentText(), self.w_group.text(), self.w_depth.value()

    def _show_tool_options(self, tool: str):
        """The active tool changed: show its options and let the bar pick its mode again."""
        for key, acts in self.opt_widgets.items():
            for a in acts:
                a.setVisible(key == tool)
        self._sync_props_bar()

    def _each_canvas(self, attr, value):
        for cv in self._canvases():
            setattr(cv, attr, value)

    def _remember_color(self, rgb: Rgb):
        new = _hex(rgb)
        hexes = ([new] + [h for h in map(_hex, self.recent_colors) if h != new])[:RECENT_COLORS]
        self.recent_colors = [_rgb(QtGui.QColor(h)) for h in hexes]
        self.prefs.set("recent_colors", hexes)

    def pick_stroke(self):
        """`More colours…`: the dialog opens on the colour the swatch shows, the selected markup's or the default."""
        c = W.QColorDialog.getColor(_qcolor(self.btn_stroke.rgb or self.color), self)
        if c.isValid():
            self._set_stroke(_rgb(c))

    def pick_fill(self):
        c = W.QColorDialog.getColor(_qcolor(self.btn_fill.rgb or (1.0, 1.0, 1.0)), self)
        if c.isValid():
            self._set_fill(_rgb(c))

    def _set_stroke(self, rgb: Rgb):
        """Selected markup if there is one, otherwise the default for new markups. The bar repaints the swatch from the model."""
        m = self._selected()
        if m is not None:
            if not self._prop(lambda m: m.set_colors(stroke=rgb)):
                return                       # refused: nothing changed, so nothing to remember
        else:
            self.color = rgb
            self._each_canvas("color", rgb)
            self._sync_props_bar()
        self._remember_color(rgb)

    def _set_fill(self, rgb: Rgb | None):
        """Selected markup if there is one, otherwise the default for new markups. None is `No fill`."""
        m = self._selected()
        if m is not None:
            if rgb is None and not _has_fill(m):
                return                       # already no fill: not an edit
            if not self._prop(lambda m: m.set_colors(fill=() if rgb is None else rgb)):
                return
        else:
            self.fill_color = rgb
            self._each_canvas("fill", rgb)
            self._sync_props_bar()
        if rgb is not None:
            self._remember_color(rgb)

    def _set_numeric(self, attr, value):
        m = self._selected()
        if m is not None:
            self._prop((lambda m: m.set_width(value)) if attr == "width" else (lambda m: m.set_opacity(value)))
        else:
            self._each_canvas(attr, value)
