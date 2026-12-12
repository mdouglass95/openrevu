"""The side and bottom panels (openrevu/gui/panels/). Fixtures `app`, `win`, `default_theme_after`: tests/conftest.py."""
import pytest

pytest.importorskip("PyQt5")

from openrevu import theme


def ink(icon, px=22):
    img = icon.pixmap(px, px).toImage()
    return {img.pixelColor(x, y).name() for x in range(img.width()) for y in range(img.height())
            if img.pixelColor(x, y).alpha() == 255}


def test_panel_tab_icons_follow_a_theme_switch(win, app, default_theme_after):
    theme.apply(app, "light")
    app.processEvents()
    assert ink(win.left_tabs.tabIcon(0)) == {theme.LIGHT.text}
