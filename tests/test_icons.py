import os
import re

import pytest

pytest.importorskip("PyQt5")
from PyQt5 import QtCore, QtGui, QtWidgets

from openrevu import icons, theme
from openrevu.gui import TOOL_GROUPS


@pytest.fixture(scope="module", autouse=True)
def _app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


def test_every_mapped_icon_file_is_bundled():
    missing = [f for f in icons.FILES.values() if not os.path.exists(os.path.join(icons.SVG_DIR, f + ".svg"))]
    assert missing == []


def test_licence_text_ships_with_the_icons():
    text = open(os.path.join(icons.SVG_DIR, "LICENSE-fluent.txt"), encoding="utf-8").read()
    assert "MIT License" in text and "Microsoft Corporation" in text


def test_no_unused_svg_files_are_bundled():
    on_disk = {f[:-4] for f in os.listdir(icons.SVG_DIR) if f.endswith(".svg")}
    assert on_disk == set(icons.FILES.values())


TOOLS = ["Select", "Pan"] + [t for names in TOOL_GROUPS.values() for t in names]


def test_every_tool_and_mapped_name_has_a_real_16px_icon():
    for name in TOOLS + list(icons.FILES):
        assert icons.has_icon(name), f"no icon for {name}"
        img = icons.tool_icon(name).pixmap(16, 16).toImage()
        assert img.width() == 16
        opaque = sum(1 for x in range(16) for y in range(16) if img.pixelColor(x, y).alpha() > 0)
        assert opaque > 10, f"icon {name} drew nothing"


def test_icons_are_drawn_on_the_16px_pixel_grid():
    """A glyph drawn for 16 px lands its strokes on whole pixels, so at 16 px more of its inked pixels are solid rather
    than the grey fringe a 24 px design leaves when it is scaled down. Lucide (24 px) scored 27%, Fluent 16 scores 48%:
    curves and diagonals always leave some fringe."""
    solid = inked = 0
    for name in TOOLS + list(icons.FILES):
        img = icons.tool_icon(name).pixmap(16, 16).toImage()
        alphas = [img.pixelColor(x, y).alpha() for x in range(16) for y in range(16)]
        inked += sum(1 for a in alphas if a > 0)
        solid += sum(1 for a in alphas if a > 200)
    assert solid / inked > 0.4, f"only {solid / inked:.0%} of inked pixels are solid"


def test_unknown_icon_name_gives_a_visible_fallback_not_an_empty_button():
    img = icons.tool_icon("no-such-icon").pixmap(24, 24).toImage()
    assert any(img.pixelColor(x, y).alpha() > 0 for x in range(24) for y in range(24))


@pytest.fixture
def themed(_app):
    """Run a test under each theme, then put the default back."""
    yield lambda name: theme.apply(_app, name)
    theme.apply(_app, theme.DEFAULT)


def ink_of(icon, size=24):
    """The colour most of the icon's opaque pixels have."""
    img = icon.pixmap(size, size).toImage()
    px = [img.pixelColor(x, y) for x in range(size) for y in range(size) if img.pixelColor(x, y).alpha() == 255]
    return max(set(c.name() for c in px), key=lambda n: sum(1 for c in px if c.name() == n))


@pytest.mark.parametrize("name", ["dark", "light"])
def test_measure_tools_take_the_accent_and_others_the_text_colour(themed, name):
    t = themed(name)
    assert ink_of(icons.tool_icon("Length")) == t.accent
    assert ink_of(icons.tool_icon("Rectangle")) == t.text


def test_an_icon_follows_a_theme_switch_without_being_rebuilt(themed):
    icon = icons.tool_icon("Rectangle")
    themed("dark")
    dark = ink_of(icon)
    themed("light")
    assert dark == theme.DARK.text and ink_of(icon) == theme.LIGHT.text


def test_an_icon_can_be_turned_and_still_follows_the_theme(themed):
    """West-side tabs ask for a quarter turn so the glyph reads upright."""
    themed("dark")
    plain, turned = icons.tool_icon("Stamp"), icons.tool_icon("Stamp", rotate=90)
    expected = plain.pixmap(22, 22).transformed(QtGui.QTransform().rotate(90), QtCore.Qt.SmoothTransformation).toImage()
    assert turned.pixmap(22, 22).toImage() == expected and expected != plain.pixmap(22, 22).toImage()
    themed("light")
    assert ink_of(turned, 22) == theme.LIGHT.text


def contrast(a, b):
    def lum(hex_):
        c = QtGui.QColor(hex_)
        ch = [v / 255 for v in (c.red(), c.green(), c.blue())]
        ch = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in ch]
        return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2]
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def ink_in(icon, mode, state=QtGui.QIcon.Off, size=16):
    img = icon.pixmap(QtCore.QSize(size, size), mode, state).toImage()
    px = [img.pixelColor(x, y).name() for x in range(size) for y in range(size) if img.pixelColor(x, y).alpha() == 255]
    return max(set(px), key=px.count)


@pytest.mark.parametrize("name", ["dark", "light"])
def test_the_checked_tool_reads_on_its_fill(themed, name):
    """A checked tool button sits on the accent_muted fill; its glyph, measure tools included, must stand out."""
    t = themed(name)
    for tool in ("Rectangle", "Length"):
        ink = ink_in(icons.tool_icon(tool), QtGui.QIcon.Normal, QtGui.QIcon.On)
        assert contrast(ink, t.accent_muted) >= 4.5, f"{tool} checked: {ink} on {t.accent_muted}"


@pytest.mark.parametrize("name", ["dark", "light"])
def test_a_selected_icon_takes_the_text_colour_for_the_accent_fill(themed, name):
    t = themed(name)
    assert ink_in(icons.tool_icon("Length"), QtGui.QIcon.Selected) == t.on_accent
    assert ink_in(icons.tool_icon("Rectangle"), QtGui.QIcon.Selected) == t.on_accent


@pytest.mark.parametrize("name", ["dark", "light"])
def test_an_active_icon_keeps_its_normal_colour(themed, name):
    t = themed(name)
    assert ink_in(icons.tool_icon("Length"), QtGui.QIcon.Active) == t.accent
    assert ink_in(icons.tool_icon("Rectangle"), QtGui.QIcon.Active) == t.text


def test_a_disabled_icon_is_muted(themed):
    t = themed("dark")
    pm = icons.tool_icon("Rectangle").pixmap(QtCore.QSize(24, 24), QtGui.QIcon.Disabled)
    img = pm.toImage()
    px = {img.pixelColor(x, y).name() for x in range(24) for y in range(24) if img.pixelColor(x, y).alpha() == 255}
    assert px == {t.muted}


def test_every_bundled_glyph_is_drawn_on_a_16px_grid_in_one_colour():
    for f in os.listdir(icons.SVG_DIR):
        if f.endswith(".svg"):
            text = open(os.path.join(icons.SVG_DIR, f), encoding="utf-8").read()
            assert 'viewBox="0 0 16 16"' in text, f
            assert "currentColor" in text and not re.search(r"#[0-9a-fA-F]{3,6}", text), f


def test_colour_is_filled_in_when_drawn():
    svg = icons._svg_for("Stamp", "#ff0000")
    assert "#ff0000" in svg and "currentColor" not in svg


def test_icons_are_declared_as_package_data():
    tomllib = pytest.importorskip("tomllib")
    import pathlib
    meta = tomllib.loads((pathlib.Path(__file__).resolve().parent.parent / "pyproject.toml").read_text())
    assert "icons_svg/*.svg" in meta["tool"]["setuptools"]["package-data"]["openrevu"]


def test_icons_painted_on_a_hidpi_surface_are_sharp():
    """Item views draw icons through QIcon.paint; on a 2x screen that must render at 2x, not upscale a 1x pixmap."""
    img = QtGui.QImage(64, 64, QtGui.QImage.Format_ARGB32)
    img.fill(0)
    img.setDevicePixelRatio(2)
    p = QtGui.QPainter(img)
    icons.tool_icon("Rectangle").paint(p, QtCore.QRect(0, 0, 16, 16))
    p.end()
    blocks_differ = any(len({img.pixel(x + dx, y + dy) for dx in (0, 1) for dy in (0, 1)}) > 1
                        for x in range(0, 32, 2) for y in range(0, 32, 2))
    assert blocks_differ, "every 2x2 device-pixel block is uniform: the icon was drawn at 1x and scaled up"


@pytest.mark.parametrize("px", [18, 22, 24])
def test_a_size_between_grid_multiples_keeps_the_glyph_on_the_pixel_grid(px):
    """Scaling a 16 px glyph to 18 px smears every stroke over two pixels; the glyph is drawn at 16 px and centred."""
    img = icons.tool_icon("Viewport").pixmap(px, px).toImage()  # square, axis-aligned strokes only
    assert (img.width(), img.height()) == (px, px)
    alphas = [img.pixelColor(x, y).alpha() for x in range(px) for y in range(px)]
    assert all(a in (0, 255) for a in alphas), sorted(set(alphas))
