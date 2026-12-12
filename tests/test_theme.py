import io
import re
import tokenize
from pathlib import Path

import pytest

pytest.importorskip("PyQt5")
from PyQt5 import QtCore, QtGui, QtWidgets

from openrevu import theme

SRC = Path(theme.__file__).parent
HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture(autouse=True)
def default_theme_after(app):
    yield
    theme.apply(app, theme.DEFAULT)


def string_literals(path):
    with open(path, "rb") as f:
        for tok in tokenize.tokenize(f.readline):
            if tok.type == tokenize.STRING:
                yield tok.start[0], tok.string


@pytest.mark.parametrize("path", sorted(p for p in SRC.glob("*.py") if p.name != "theme.py"), ids=lambda p: p.name)
def test_no_module_but_theme_holds_a_hex_colour_or_font_size(path):
    """New colours go through openrevu/theme.py, so both themes and a theme switch keep working."""
    bad = [(n, s) for n, s in string_literals(path) if HEX.search(s) or "font-size" in s]
    assert bad == [], f"{path.name}: put colours and font sizes in theme.py: {bad[:3]}"


def test_both_themes_define_every_token_as_a_colour():
    for t in theme.THEMES.values():
        for name, value in vars(t).items():
            if name != "name":
                assert QtGui.QColor(value).isValid(), f"{t.name}.{name} = {value!r}"


def test_dark_is_the_default_and_the_light_theme_is_lighter():
    assert theme.DEFAULT == "dark"
    assert QtGui.QColor(theme.LIGHT.window).lightness() > QtGui.QColor(theme.DARK.window).lightness()


def test_apply_sets_palette_font_and_stylesheet_from_the_tokens(app):
    theme.apply(app, "light")
    assert app.palette().window().color().name() == theme.LIGHT.window
    assert app.palette().highlight().color().name() == theme.LIGHT.accent
    assert app.font().pointSizeF() == theme.FONT_PT
    assert theme.LIGHT.border in app.styleSheet() and theme.DARK.border not in app.styleSheet()
    assert theme.current() is theme.LIGHT


def test_apply_an_unknown_name_falls_back_to_the_default(app):
    assert theme.apply(app, "solarized") is theme.DARK


def test_apply_twice_does_not_rebuild_the_stylesheet(app, monkeypatch):
    theme.apply(app, "dark")
    monkeypatch.setattr(theme, "stylesheet", lambda t: pytest.fail("rebuilt"))
    theme.apply(app, "dark")


def test_combo_popup_rows_follow_the_stylesheet_row_height(app):
    theme.apply(app, "dark")
    box = theme.Combo()
    box.addItems(["a", "b", "c"])
    box.show()
    box.showPopup()
    app.processEvents()
    assert box.view().sizeHintForRow(0) >= theme.ROW_PX
    box.hidePopup()


def test_table_rows_are_compact(app):
    theme.apply(app, "dark")
    table = QtWidgets.QTableWidget(3, 2)
    assert 18 <= table.verticalHeader().defaultSectionSize() <= 22        # about 20 px, Fusion's default is 30


def test_table_columns_keep_their_width(app):
    """The compact row height must not shrink columns: QHeaderView rules apply to both orientations."""
    theme.apply(app, "dark")
    table = QtWidgets.QTableWidget(3, 2)
    assert table.horizontalHeader().defaultSectionSize() >= 80               # Fusion's default is about 100


def test_mnemonics_are_underlined_only_while_alt_is_held(app):
    theme.apply(app, "dark")
    w = QtWidgets.QWidget()

    def underlined():
        return bool(app.style().styleHint(QtWidgets.QStyle.SH_UnderlineShortcut, None, w))

    def key(kind):
        app.sendEvent(w, QtGui.QKeyEvent(kind, QtCore.Qt.Key_Alt, QtCore.Qt.AltModifier))

    assert not underlined()
    key(QtCore.QEvent.KeyPress)
    assert underlined()
    key(QtCore.QEvent.KeyRelease)
    assert not underlined()
