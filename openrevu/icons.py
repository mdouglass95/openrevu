"""Icons for tools and actions.

Icons are drawn for a 16 px grid: most come from Fluent UI System Icons, 16 Regular (MIT licence, bundled in icons_svg/
with its licence text). The domain glyphs Fluent lacks (cloud, measurements, stamp, Squiggly, Redact) are openrevu-*
files drawn on the same grid with 1 px square-ended strokes. Icons are drawn from SVG text, so they stay sharp at any size, and they take their colour from the active theme
when they are painted, so a theme switch needs no rebuild."""
from __future__ import annotations

import os

from PyQt5 import QtCore, QtGui, QtSvg

from . import theme

SVG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons_svg")
GRID = 16  # every glyph in SVG_DIR is drawn on a 16 px grid

# icon name -> file in icons_svg/ (without .svg). Tool names match the tool names used by the canvas.
# openrevu-* files are drawn for this app on the same 16 px grid; the rest are Fluent UI System Icons, 16 Regular.
FILES = {
    # tools
    "Select": "cursor", "Pan": "hand_left", "Rectangle": "rectangle_landscape", "Ellipse": "circle",
    "Line": "line_horizontal_1", "Arrow": "arrow_up_right", "Polyline": "openrevu-polyline",
    "Cloud": "openrevu-cloud", "Pen": "pen", "Highlight": "highlight", "Underline": "text_underline",
    "Strikeout": "text_strikethrough", "Text": "text_t", "Callout": "comment", "Note": "note",
    "Stamp": "openrevu-stamp", "Signature": "signature", "Calibrate": "openrevu-calibrate",
    "Length": "openrevu-length", "Perimeter": "openrevu-perimeter", "Area": "openrevu-area", "Fill": "paint_bucket",
    "RectArea": "square_hint", "EllipseArea": "circle_hint", "Volume": "cube", "Diameter": "openrevu-diameter",
    "Angle": "openrevu-angle", "Count": "openrevu-count", "Viewport": "openrevu-viewport", "Image": "image",
    "Snapshot": "camera", "Link": "link", "CopyText": "scan_text", "Squiggly": "openrevu-squiggly",
    "Redact": "openrevu-redact",
    # actions and panels
    "open": "folder_open", "save": "save", "undo": "arrow_undo", "redo": "arrow_redo", "zoom-in": "zoom_in",
    "zoom-out": "zoom_out", "fit-width": "arrow_bidirectional_left_right", "fit-page": "full_screen_maximize",
    "page-up": "chevron_up", "page-down": "chevron_down", "page-first": "openrevu-page-first",
    "page-last": "openrevu-page-last", "back": "arrow_left", "forward": "arrow_right",
    "print": "print", "search": "search", "delete": "delete", "copy": "copy", "duplicate": "add_square_multiple",
    "bookmark": "bookmark", "thumbnails": "grid",
    "layers": "layer_diagonal", "properties": "options", "toolchest": "toolbox", "measure": "ruler",
    "images": "image_multiple", "add": "add", "close": "dismiss", "keep": "pin", "reply": "arrow_reply",
    "auto": "wand", "line-colour": "color_line", "fill-colour": "color_fill", "sheets": "document_multiple",
}
MEASURE_TOOLS = {"Calibrate", "Length", "Perimeter", "Area", "Fill", "RectArea", "EllipseArea", "Volume",
                 "Diameter", "Angle", "Count", "Viewport"}
_cache: dict = {}


def _svg_for(name: str, color: str) -> str | None:
    """SVG text for an icon in one colour. None if the name is unknown."""
    file = FILES.get(name)
    if file is None:
        return None
    try:
        with open(os.path.join(SVG_DIR, file + ".svg"), encoding="utf-8") as f:
            return f.read().replace("currentColor", color)
    except OSError:
        return None


def _render(svg: str, px: int) -> QtGui.QPixmap:
    """The glyphs are drawn on a 16 px grid, so they are drawn at the largest whole multiple of 16 that fits and
    centred: scaling one to 18 px would smear every 1 px stroke over two pixels."""
    glyph = px - px % GRID if px >= GRID else px
    pad = (px - glyph) // 2
    pm = QtGui.QPixmap(px, px)
    pm.fill(QtCore.Qt.transparent)
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing)
    QtSvg.QSvgRenderer(QtCore.QByteArray(svg.encode("utf-8"))).render(p, QtCore.QRectF(pad, pad, glyph, glyph))
    p.end()
    return pm


def _ink(name: str, mode, state=QtGui.QIcon.Off) -> str:
    """Measure tools take the accent colour, everything else the text colour. A disabled icon is muted, a selected one
    sits on the accent fill, and a checked tool sits on accent_muted, where the accent would not read."""
    t = theme.current()
    if mode == QtGui.QIcon.Disabled:
        return t.muted
    if mode == QtGui.QIcon.Selected:
        return t.on_accent
    if state == QtGui.QIcon.On:
        return t.text
    return t.accent if name in MEASURE_TOOLS else t.text


class _ThemedIcon(QtGui.QIconEngine):
    """Draws one icon in the colour the active theme gives it, at whatever size the widget asks for."""

    def __init__(self, name: str, rotate: int = 0):
        super().__init__()
        self.name = name
        self.rotate = rotate

    def _pixmap(self, size: QtCore.QSize, mode, state, scale: float = 1.0) -> QtGui.QPixmap:
        colour = _ink(self.name, mode, state)
        px = max(1, round(min(size.width(), size.height()) * scale))
        key = (self.name, colour, px)
        if key not in _cache:
            svg = _svg_for(self.name, colour)
            if svg is None:  # unknown name: a neutral dot, never an empty button
                svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><circle cx="12" cy="12" r="3" '
                       f'fill="{colour}"/></svg>')
            _cache[key] = _render(svg, px)
        pm = QtGui.QPixmap(_cache[key])
        if self.rotate:
            pm = pm.transformed(QtGui.QTransform().rotate(self.rotate), QtCore.Qt.SmoothTransformation)
        pm.setDevicePixelRatio(scale)
        return pm

    def pixmap(self, size, mode, state):
        return self._pixmap(size, mode, state)

    def paint(self, painter, rect, mode, state):
        # Item views draw icons through here: render at the surface's pixel ratio so 2x screens stay sharp.
        painter.drawPixmap(rect.topLeft(), self._pixmap(rect.size(), mode, state, painter.device().devicePixelRatioF()))

    def clone(self):
        return _ThemedIcon(self.name, self.rotate)


def tool_icon(name: str, rotate: int = 0) -> QtGui.QIcon:
    """Icon for a tool or action name, in the active theme's colours. `rotate` turns it clockwise by that many degrees:
    Qt turns the contents of a west-side tab 90 degrees counter-clockwise, so those icons ask for 90."""
    return QtGui.QIcon(_ThemedIcon(name, rotate))


def has_icon(name: str) -> bool:
    return _svg_for(name, "currentColor") is not None
