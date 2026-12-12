"""The Properties toolbar (openrevu/gui/properties_bar.py). Fixtures `app`, `win`, `default_theme_after`: tests/conftest.py."""
import pytest

pytest.importorskip("PyQt5")
from PyQt5 import QtGui, QtWidgets

from openrevu import theme


def ink(icon, px=22):
    img = icon.pixmap(px, px).toImage()
    return {img.pixelColor(x, y).name() for x in range(img.width()) for y in range(img.height())
            if img.pixelColor(x, y).alpha() == 255}


def test_glyph_labels_follow_a_theme_switch(win, app, default_theme_after):
    theme.apply(app, "light")
    app.processEvents()
    label = next(b for b in win.props_bar.findChildren(QtWidgets.QLabel) if b.toolTip() == "Line colour")
    assert ink(QtGui.QIcon(label.pixmap())) == {theme.LIGHT.text}


def test_glyphs_are_18px_labels_not_buttons(win):
    """The pen and bucket in front of the swatches only name them: no button that lights up and does nothing."""
    glyphs = [w for w in win.props_bar.findChildren(QtWidgets.QWidget) if w.toolTip() in ("Line colour", "Fill colour")]
    assert len(glyphs) == 2
    for g in glyphs:
        assert isinstance(g, QtWidgets.QLabel)
        assert (g.pixmap().width(), g.pixmap().height()) == (18, 18)


def test_swatch_keeps_only_its_markup_colour_in_its_own_style(win):
    win._paint_swatch(win.btn_stroke, (0.0, 0.0, 1.0))
    assert win.btn_stroke.styleSheet().replace(" ", "") == "background-color:rgb(0,0,255);"
    assert win.btn_stroke.grab().toImage().pixelColor(15, 10).name() == "#0000ff"
    win._paint_swatch(win.btn_fill, None)
    assert win.btn_fill.text() == "∅" and win.btn_fill.styleSheet() == ""
    assert win.btn_fill.grab().toImage().pixelColor(15, 3).name() == theme.current().panel


def test_selecting_a_markup_shows_its_width_and_opacity(win):
    win.doc.add_rect(0, (100, 100, 200, 200), (0, 0, 1), width=4.0, opacity=0.5)
    m = win.doc.markups()[0]
    win.cv.select(m)
    assert (win.w_width.value(), win.w_opacity.value()) == (4.0, 0.5)
    win.cv.select(None)
    assert (win.w_width.value(), win.w_opacity.value()) == (win.cv.width, win.cv.opacity)


def test_the_bar_is_disabled_on_the_start_page(win):
    assert win.props_bar.isEnabled()
    win.close_tab(0)
    assert not win.props_bar.isEnabled()
