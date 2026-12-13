"""The Properties toolbar (openrevu/gui/properties_bar.py). Fixtures `app`, `win`, `default_theme_after`: tests/conftest.py."""
import pytest

pytest.importorskip("PyQt5")
from PyQt5 import QtCore, QtGui, QtWidgets

from openrevu import theme
from tests.test_gui import drag


def select_first_markup(w):
    m = w.doc.markups()[0]
    w.cv.select(m)
    return m


def add_rect(w, **kw):
    w.doc.add_rect(0, (100, 100, 200, 200), (0, 0, 1), **kw)
    w.cv.reload()
    return w.doc.markups()[0]


def add_text_box(w):
    w.doc.add_text(0, (100, 100, 250, 150), "hi")
    w.cv.reload()
    return w.doc.markups()[0]


def shown(*widgets):
    """Are all of these widgets showing? A toolbar applies its actions' visibility on the next event-loop turn."""
    QtWidgets.QApplication.processEvents()
    return all(w.isVisible() for w in widgets)


def labels(bar):
    QtWidgets.QApplication.processEvents()
    return {lbl.text() for lbl in bar.findChildren(QtWidgets.QLabel) if lbl.isVisible()}


def menu_texts(btn):
    return [a.text() for a in btn.menu().actions()]


def open_menu(btn):
    """Pop the button's menu up the way a click does (popup, not a blocking exec_). The caller hides it."""
    menu = btn.menu()
    menu.popup(btn.mapToGlobal(QtCore.QPoint(0, btn.height())))
    QtWidgets.QApplication.processEvents()
    return menu


def recent_chips(btn):
    """The hex colours of the Recent colours palette in a button's menu, newest first."""
    palettes = [a.defaultWidget() for a in btn.menu().actions() if isinstance(a, QtWidgets.QWidgetAction)]
    return [c.toolTip() for c in palettes[1].findChildren(QtWidgets.QToolButton)] if len(palettes) > 1 else []


# ---------- the mode is one explicit value ----------
def test_bar_mode_is_picked_from_the_tool_and_the_selection():
    from openrevu.gui.properties_bar import BarMode, bar_mode
    assert bar_mode(None, False) is BarMode.DOCUMENT                   # no document
    assert bar_mode("Select", False) is BarMode.DOCUMENT
    assert bar_mode("Pan", False) is BarMode.DOCUMENT
    assert bar_mode("Rectangle", False) is BarMode.PROPERTIES
    assert bar_mode("Select", True) is BarMode.PROPERTIES
    assert bar_mode("Calibrate", True) is BarMode.PROPERTIES           # a selection always shows its markup


# Each tool the app defines, by whether it draws with the bar's line, fill, width and opacity. A new tool fails
# test_every_tool_is_classified_for_the_bar until it is listed here, and in STYLED_TOOLS when it is styled.
STYLED = {"Rectangle", "Ellipse", "Line", "Arrow", "Polyline", "Cloud", "Pen", "Highlight", "Text", "Callout", "Stamp"}
UNSTYLED = {"Select", "Pan", "Underline", "Strikeout", "Squiggly", "Note", "Signature", "Redact", "Image", "Snapshot",
            "CopyText", "Link", "Calibrate", "Length", "Perimeter", "Area", "Fill", "RectArea", "EllipseArea", "Volume",
            "Diameter", "Angle", "Count", "Viewport"}


def test_every_tool_is_classified_for_the_bar(win):
    assert set(win.tool_actions) == STYLED | UNSTYLED and not STYLED & UNSTYLED


@pytest.mark.parametrize("tool", sorted(STYLED | UNSTYLED))
def test_the_bar_shows_the_properties_only_for_the_tools_that_use_them(win, tool):
    win.set_tool(tool)
    assert shown(win.btn_stroke) == (tool in STYLED)
    assert shown(win.lbl_doc_name) == (tool not in STYLED)
    win.cv.select(None)


def test_nothing_selected_with_select_active_shows_the_file_name_and_page_count(win):
    assert win.cv.tool == "Select" and win.cv.selected is None
    assert shown(win.lbl_doc_name) and win.lbl_doc_name.text() == "a.pdf"
    assert shown(win.lbl_doc_pages) and win.lbl_doc_pages.text() == "3 pages"
    assert not shown(win.btn_stroke) and not shown(win.w_opacity)


def test_a_selected_markup_shows_the_markup_fields_instead(win):
    add_rect(win)
    select_first_markup(win)
    assert not shown(win.lbl_doc_name)
    assert shown(win.btn_stroke, win.btn_fill, win.w_width, win.w_opacity)
    assert {"Line:", "Fill:", "Width:", "Opacity:"} <= labels(win.props_bar)
    win.cv.select(None)
    assert shown(win.lbl_doc_name) and not shown(win.btn_stroke)


def test_a_drawing_tool_shows_the_properties_and_select_brings_the_document_back(win):
    win.set_tool("Rectangle")
    assert shown(win.btn_stroke) and not shown(win.lbl_doc_name)
    win.set_tool("Select")
    assert shown(win.lbl_doc_name) and not shown(win.btn_stroke)


def test_the_page_count_follows_the_document(win, monkeypatch):
    monkeypatch.setattr(win, "_ask_pages", lambda *a, **k: [2])
    win.delete_pages()                                   # Document > Delete pages…
    assert win.lbl_doc_pages.text() == "2 pages"


def test_tool_options_keep_their_rules(win):
    win.set_tool("Stamp")
    assert all(a.isVisible() for a in win.opt_widgets["Stamp"]) and shown(win.btn_stroke)
    win.set_tool("Select")
    assert not any(a.isVisible() for acts in win.opt_widgets.values() for a in acts)


def test_keep_tool_is_the_toggle_at_the_right_end(win):
    win.set_tool("Stamp")                                # a busy bar: every other field is showing
    QtWidgets.QApplication.processEvents()
    keep = win.props_bar.widgetForAction(win.act_keep)
    others = [win.props_bar.widgetForAction(a) for a in win.props_bar.actions() if a is not win.act_keep and a.isVisible()]
    assert others and all(keep.geometry().left() >= o.geometry().right() for o in others)
    keep.click()
    assert win.act_keep.isChecked()


def test_the_bar_is_hidden_on_the_start_page_and_back_with_a_document(win, app):
    assert shown(win.props_bar)
    path = win.doc.path
    win.close_tab(0)
    assert not shown(win.props_bar)              # nothing to show or edit: no empty row above the start page
    win.open(path)
    assert shown(win.props_bar)


# ---------- width and opacity ----------
def test_the_width_field_shows_its_unit_and_its_label_sits_outside(win):
    win.set_tool("Rectangle")
    assert win.w_width.text() == "1.50 pt"
    assert {"Width:", "Opacity:"} <= labels(win.props_bar)


def test_opacity_is_a_percent_in_steps_of_five(win):
    win.set_tool("Rectangle")
    assert win.w_opacity.text() == "100%"
    win.w_opacity.stepDown()
    assert win.w_opacity.text() == "95%"
    win.w_opacity.setValue(500)
    assert win.w_opacity.text() == "100%"                 # clamped


def test_opacity_50_percent_sets_half_on_the_selected_markup(win):
    add_rect(win)
    m = select_first_markup(win)
    win.w_opacity.setValue(50)
    assert win.doc.markups()[0].annot.opacity == pytest.approx(0.5)
    assert win.cv.opacity == 1.0                    # the default for new markups is untouched
    assert m.xref == win.doc.markups()[0].xref


def test_opacity_50_percent_applies_to_new_markups(win):
    win.set_tool("Rectangle")
    win.w_opacity.setValue(50)
    assert win.cv.opacity == pytest.approx(0.5)
    drag(win, 0, (100, 150), (200, 220))
    assert win.doc.markups()[0].annot.opacity == pytest.approx(0.5)


def test_selecting_a_markup_shows_its_width_and_opacity(win):
    add_rect(win, width=4.0, opacity=0.5)
    select_first_markup(win)
    assert (win.w_width.text(), win.w_opacity.text()) == ("4.00 pt", "50%")
    win.cv.select(None)
    win.set_tool("Rectangle")
    assert (win.w_width.value(), win.w_opacity.value()) == (win.cv.width, round(win.cv.opacity * 100))


# ---------- colour buttons ----------
def test_colour_menus_hold_palette_no_fill_and_more_colours(win):
    assert menu_texts(win.btn_stroke)[-1] == "More colours…" and "No fill" not in menu_texts(win.btn_stroke)
    assert "Standard colours" in menu_texts(win.btn_fill)
    assert menu_texts(win.btn_fill)[-2:] == ["No fill", "More colours…"]


def test_a_palette_swatch_sets_the_line_colour(win):
    win.set_tool("Rectangle")
    chip = next(b for b in win.btn_stroke.menu().findChildren(QtWidgets.QToolButton) if b.toolTip() == "#004cff")
    chip.click()
    assert win.color == pytest.approx((0.0, 0.3, 1.0), abs=0.01) and win.cv.color == win.color


def test_chosen_colours_become_recent_colours(win):
    assert "Recent colours" not in menu_texts(win.btn_fill)
    win._set_stroke((0.1, 0.2, 0.3))
    menu = open_menu(win.btn_fill)
    try:
        assert "Recent colours" in menu_texts(win.btn_fill)
        assert recent_chips(win.btn_fill) == ["#1a334c"]
    finally:
        menu.hide()


def test_more_colours_opens_the_colour_dialog(win, monkeypatch):
    seen = []
    monkeypatch.setattr(QtWidgets.QColorDialog, "getColor",
                        staticmethod(lambda *a, **k: seen.append(1) or QtGui.QColor(0, 255, 0)))
    next(a for a in win.btn_stroke.menu().actions() if a.text() == "More colours…").trigger()
    assert seen and win.color == (0.0, 1.0, 0.0)


def test_no_fill_clears_the_fill_of_the_selected_markup(win):
    add_rect(win)
    m = select_first_markup(win)
    m.set_colors(fill=(1.0, 1.0, 0.0))
    win.cv.select(None)
    win.cv.select(win.doc.markups()[0])
    assert tuple(win.doc.markups()[0].annot.colors["fill"]) == (1.0, 1.0, 0.0)
    next(a for a in win.btn_fill.menu().actions() if a.text() == "No fill").trigger()
    assert not win.doc.markups()[0].annot.colors.get("fill")


def test_no_fill_clears_the_default_fill_for_new_markups(win):
    win._set_fill((1.0, 1.0, 0.0))
    assert win.cv.fill == (1.0, 1.0, 0.0)
    next(a for a in win.btn_fill.menu().actions() if a.text() == "No fill").trigger()
    assert win.fill_color is None and win.cv.fill is None


def test_an_empty_fill_swatch_draws_a_diagonal_slash_not_a_glyph(win):
    win.set_tool("Rectangle")
    win._set_fill(None)
    img = win.btn_fill.grab().toImage()
    panel = QtGui.QColor(theme.current().panel).name()
    inside = [img.pixelColor(x, y).name() for x in range(3, 26) for y in range(3, 18)]
    assert 10 < sum(c != panel for c in inside) < 120      # a thin slash, not a solid block
    assert img.pixelColor(0, 10).name() == theme.current().border


def test_swatch_shows_its_markup_colour_and_follows_the_theme_border(win, app, default_theme_after):
    win.set_tool("Rectangle")
    win._set_stroke((0.0, 0.0, 1.0))
    assert win.btn_stroke.grab().toImage().pixelColor(15, 10).name() == "#0000ff"
    theme.apply(app, "light")
    app.processEvents()
    assert win.btn_stroke.grab().toImage().pixelColor(0, 10).name() == theme.LIGHT.border


def test_recent_colours_drop_repeats_put_the_newest_first_and_keep_eight(win):
    for i in range(10):
        win._set_stroke((i / 10, 0.0, 0.0))
    win._set_stroke((0.2, 0.0, 0.0))          # chosen again: moves to the front, not listed twice
    menu = open_menu(win.btn_fill)
    try:
        hexes = recent_chips(win.btn_fill)
    finally:
        menu.hide()
    assert len(hexes) == 8 and len(set(hexes)) == 8
    assert hexes[0] == "#330000" and hexes[1] == "#e60000"


@pytest.mark.parametrize("saved, expected", [("#ff0000", 1), ([f"#0000{i:02x}" for i in range(10)], 8)])
def test_recent_colours_come_back_from_preferences(win, saved, expected):
    from openrevu.gui import Main
    win.prefs.set("recent_colors", saved)
    again = Main(prefs=win.prefs)
    try:
        assert len(recent_chips(again.btn_fill)) == expected
    finally:
        again.close()


def test_the_depth_label_sits_outside_its_box(win):
    win.set_tool("Volume")
    assert "Depth:" in labels(win.props_bar)


@pytest.mark.parametrize("button, part", [("btn_stroke", "stroke"), ("btn_fill", "fill")])
def test_more_colours_starts_at_the_selected_markups_colour(win, monkeypatch, button, part):
    m = add_rect(win)
    m.set_colors(fill=(0.0, 1.0, 0.0))
    win.cv.reload()
    select_first_markup(win)
    seen = []
    monkeypatch.setattr(QtWidgets.QColorDialog, "getColor",
                        staticmethod(lambda initial=None, *a, **k: seen.append(initial) or QtGui.QColor()))
    next(a for a in getattr(win, button).menu().actions() if a.text() == "More colours…").trigger()
    want = {"stroke": "#0000ff", "fill": "#00ff00"}[part]
    assert seen and seen[0].name() == want


# ---------- a refused edit must not leave a stale selection ----------
REFUSED = [("line colour", lambda w: w._set_stroke((0.0, 0.0, 1.0))), ("no fill", lambda w: w._set_fill(None))]


@pytest.mark.parametrize("pick", [p for _, p in REFUSED], ids=[n for n, _ in REFUSED])
def test_a_refused_colour_leaves_a_live_selection(win, pick):
    m = add_text_box(win)                       # PyMuPDF takes no line or fill colour on a FreeText markup
    win.cv.select(m)
    pick(win)
    assert win.statusBar().currentMessage()
    assert win.cv.selected is not None and win.cv.selected.xref == m.xref
    assert win.cv.selected.kind == "FreeText"           # reads the annotation: raises if the selection is stale
    win.set_tool("Rectangle")                           # re-syncs the bar from the selection
    assert shown(win.btn_stroke)


def test_closing_another_tab_after_a_refused_colour_does_not_raise(win, tmp_path):
    import fitz
    other = tmp_path / "b.pdf"
    d = fitz.open()
    d.new_page()
    d.save(other)
    win.cv.select(add_text_box(win))
    win._set_stroke((0.0, 0.0, 1.0))
    win.open(str(other))
    win.close_tab(1)                                    # a.pdf is current again and its bar syncs
    assert win.cv.selected is not None and win.cv.selected.kind == "FreeText"


def test_a_text_box_takes_no_line_or_fill_colour_so_those_menus_are_off(win):
    win.cv.select(add_text_box(win))
    assert not win.btn_stroke.isEnabled() and not win.btn_fill.isEnabled()
    win.cv.select(None)
    assert win.btn_stroke.isEnabled() and win.btn_fill.isEnabled()
    add_rect(win)
    win.cv.select(win.doc.markups()[1])
    assert win.btn_stroke.isEnabled() and win.btn_fill.isEnabled()


def test_undoing_the_creation_of_the_selected_markup_clears_the_selection_without_an_error(win):
    add_rect(win)
    select_first_markup(win)
    win.undo()                                           # the markup is gone: the bar syncs with no selection
    assert win.cv.selected is None and win.doc.markups() == []
    assert shown(win.lbl_doc_name) and not shown(win.btn_stroke)


# ---------- No fill on a markup with no fill changes nothing ----------
def add_ink(w):
    w.doc.add_freehand(0, [(100, 100), (150, 150), (200, 120)])
    w.cv.reload()
    return w.doc.markups()[0]


@pytest.mark.parametrize("make", [add_ink, add_rect], ids=["ink", "unfilled rectangle"])
def test_no_fill_on_a_markup_without_a_fill_is_not_an_edit(win, make):
    win.cv.select(make(win))
    win.doc.modified = False
    steps = win.doc.undo_steps
    win._set_fill(None)
    assert not win.doc.modified and win.doc.undo_steps == steps


# ---------- a colour is remembered, and shown, only when the edit worked ----------
@pytest.mark.parametrize("pick, button", [(lambda w, c: w._set_stroke(c), "btn_stroke"), (lambda w, c: w._set_fill(c), "btn_fill")],
                         ids=["line", "fill"])
def test_a_refused_colour_is_not_shown_on_the_swatch_or_kept_as_recent(win, pick, button):
    win.cv.select(add_text_box(win))
    pick(win, (0.0, 0.0, 1.0))
    assert getattr(win, button).rgb != (0.0, 0.0, 1.0)
    assert not win.prefs.get("recent_colors")


def test_an_accepted_colour_on_the_selected_markup_shows_on_the_swatch_and_is_recent(win):
    add_rect(win)
    select_first_markup(win)
    win._set_fill((0.0, 1.0, 0.0))
    assert win.btn_fill.rgb == pytest.approx((0.0, 1.0, 0.0), abs=0.01)
    assert win.prefs.get("recent_colors") == ["#00ff00"]


# ---------- small helpers the bar uses ----------
def test_prefs_lists_read_back_as_lists_and_recent_values_go_first_without_repeats():
    from openrevu.gui import Prefs
    p = Prefs()
    assert p.get_list("k") == []
    p.set("k", "only")                                   # QSettings returns a bare string for a one-item list
    assert p.get_list("k") == ["only"]
    for v in "abcab":
        p.push_recent("k", v, 3)
    assert p.get_list("k") == ["b", "a", "c"]


def test_percent_box_reads_and_writes_a_fraction():
    from openrevu.gui.properties_bar import PercentBox
    box = PercentBox()
    assert box.fraction() == 1.0
    box.setFraction(0.35)
    assert box.text() == "35%" and box.fraction() == pytest.approx(0.35)


def test_the_swatch_stops_where_the_chevron_strip_starts(win):
    win.set_tool("Rectangle")
    win._set_stroke((0.0, 0.0, 1.0))
    img = win.btn_stroke.grab().toImage()
    edge = win.btn_stroke.width() - theme.COLOUR_CHEVRON_PX
    assert img.pixelColor(edge - 3, 10).name() == "#0000ff"
    assert img.pixelColor(edge + 3, 10).name() != "#0000ff"


def test_files_that_are_gone_do_not_push_real_ones_off_the_recent_list(tmp_path, monkeypatch):
    from openrevu.gui.prefs import Prefs
    monkeypatch.setenv("OPENREVU_NO_SETTINGS", "1")
    kept, new = tmp_path / "kept.pdf", tmp_path / "new.pdf"
    kept.touch(); new.touch()
    p = Prefs()
    p.set("recent", [str(tmp_path / f"gone{i}.pdf") for i in range(10)] + [str(kept)])
    p.add_recent(str(new))
    assert p.recent() == [str(new), str(kept)]


def test_a_grey_line_colour_shows_as_grey_on_the_swatch(win):
    """A PDF grey is one number. The swatch shows it as the grey it draws, like the Properties panel does."""
    m = add_rect(win)
    m.set_colors(stroke=(0.5,))
    win.cv.reload()
    select_first_markup(win)
    assert win.btn_stroke.rgb == pytest.approx((0.5, 0.5, 0.5))
