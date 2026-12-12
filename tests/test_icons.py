import os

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
    text = open(os.path.join(icons.SVG_DIR, "LICENSE-lucide.txt"), encoding="utf-8").read()
    assert "ISC License" in text and "Lucide" in text


def test_no_unused_svg_files_are_bundled():
    on_disk = {f[:-4] for f in os.listdir(icons.SVG_DIR) if f.endswith(".svg")}
    assert on_disk == set(icons.FILES.values())


def test_every_tool_has_a_real_icon():
    tools = ["Select", "Pan"] + [t for names in TOOL_GROUPS.values() for t in names]
    for name in tools:
        assert icons.has_icon(name), f"no icon for tool {name}"
        pm = icons.tool_icon(name).pixmap(24, 24)
        assert not pm.isNull()
        img = pm.toImage()
        opaque = sum(1 for x in range(0, img.width()) for y in range(img.height()) if img.pixelColor(x, y).alpha() > 0)
        assert opaque > 20, f"icon {name} drew nothing"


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


def test_a_disabled_icon_is_muted(themed):
    t = themed("dark")
    pm = icons.tool_icon("Rectangle").pixmap(QtCore.QSize(24, 24), QtGui.QIcon.Disabled)
    img = pm.toImage()
    px = {img.pixelColor(x, y).name() for x in range(24) for y in range(24) if img.pixelColor(x, y).alpha() == 255}
    assert px == {t.muted}


def test_stroke_width_is_normalised_and_colour_replaced():
    svg = icons._svg_for("Stamp", "#ff0000")
    assert 'stroke="#ff0000"' in svg and "currentColor" not in svg and f'stroke-width="{icons.STROKE}"' in svg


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
