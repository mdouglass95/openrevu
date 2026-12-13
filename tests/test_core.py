import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import json
import math

import fitz
import pytest

from openrevu.core import TAG, Document, Scale, cloud_points, polygon_area


@pytest.fixture
def pdf(tmp_path):
    d = fitz.open()
    p = d.new_page(width=612, height=792)
    p.insert_text((72, 100), "Hello plan sheet")
    d.new_page()
    path = tmp_path / "t.pdf"
    d.save(path)
    return str(path)


def test_polygon_area():
    assert polygon_area([(0, 0), (10, 0), (10, 5), (0, 5)]) == 50
    assert polygon_area([(0, 0), (1, 1)]) == 0


def test_scale_calibration():
    s = Scale.from_calibration((0, 0), (100, 0), 20, "ft")  # 100pt == 20ft
    assert s.length([(0, 0), (50, 0)]) == pytest.approx(10)
    assert s.area([(0, 0), (100, 0), (100, 100), (0, 100)]) == pytest.approx(400)
    with pytest.raises(ValueError):
        Scale.from_calibration((0, 0), (0, 0), 5, "ft")
    with pytest.raises(ValueError):
        Scale.from_calibration((0, 0), (1, 0), 5, "furlong")
    assert Scale.from_json(s.to_json()) == s


def test_cloud_is_closed_polyline():
    pts = cloud_points(fitz.Rect(10, 10, 110, 60))
    assert pts[0] == pts[-1] and len(pts) > 20


def test_markups_roundtrip_and_takeoff(pdf, tmp_path):
    doc = Document(pdf)
    doc.set_scale(Scale.from_calibration((0, 0), (100, 0), 10, "m"))
    doc.add_rect(0, fitz.Rect(50, 50, 150, 100))
    doc.add_ellipse(0, fitz.Rect(50, 150, 150, 200))
    doc.add_line(0, (10, 10), (100, 100), arrow=True)
    doc.add_freehand(0, [(10, 10), (20, 30), (40, 20)])
    doc.add_cloud(0, fitz.Rect(200, 200, 300, 260))
    doc.add_highlight(0, fitz.Rect(60, 85, 200, 105))
    doc.add_text(0, fitz.Rect(300, 300, 420, 330), "check this")
    doc.add_note(1, (50, 50), "a note")
    _, ln = doc.add_length(0, [(0, 0), (100, 0), (100, 50)])
    _, ar = doc.add_area(0, [(0, 0), (100, 0), (100, 100), (0, 100)])
    doc.add_count(0, (300, 400)); doc.add_count(0, (320, 400))
    assert ln == pytest.approx(15) and ar == pytest.approx(100)
    tot = doc.takeoff()
    assert tot[("length", "m")] == pytest.approx(15)
    assert tot[("area", "m")] == pytest.approx(100)
    assert tot[("count", "ea")] == 2

    out = str(tmp_path / "out.pdf")
    doc.save(out)
    re = Document(out)
    assert re.scale.unit == "m" and re.scale.unit_per_pt == pytest.approx(0.1)
    assert re.takeoff() == pytest.approx(tot)
    assert len(re.markups()) == len(doc.markups())
    assert any(m.subject == "Cloud" for m in re.markups())


def test_save_in_place_and_delete(pdf):
    doc = Document(pdf)
    doc.add_rect(0, fitz.Rect(10, 10, 50, 50))
    doc.save()
    doc2 = Document(pdf)
    ms = doc2.markups()
    assert len(ms) == 1
    doc2.delete(ms[0])
    doc2.save()
    assert Document(pdf).markups() == []


def test_failed_in_place_save_keeps_the_document_usable(pdf, monkeypatch):
    doc = Document(pdf)
    doc.add_rect(0, fitz.Rect(10, 10, 50, 50))

    def locked(src, dst):
        raise PermissionError(13, "The process cannot access the file", dst)
    monkeypatch.setattr(os, "replace", locked)

    with pytest.raises(OSError, match="open in another program"):
        doc.save()
    assert not doc.doc.is_closed
    assert len(doc.markups()) == 1
    assert doc.modified
    assert not os.path.exists(pdf + ".tmp")

    monkeypatch.undo()
    doc.save()
    assert len(Document(pdf).markups()) == 1


def test_a_new_empty_document_takes_pages_and_undoes_them(tmp_path):
    """Issue #39: the first operation on Document() used to fail, because no PDF with zero pages can be saved."""
    doc = Document()
    doc.insert_blank()
    assert doc.doc.page_count == 1
    assert doc.undo() and doc.doc.page_count == 0
    assert doc.redo() and doc.doc.page_count == 1
    doc.save(str(tmp_path / "new.pdf"))
    assert Document(str(tmp_path / "new.pdf")).doc.page_count == 1


def test_opening_a_signed_pdf_sets_the_signed_flag(signed_pdf, pdf):
    assert Document(signed_pdf).signed
    assert not Document(pdf).signed
    assert not Document().signed


def test_a_blank_signature_field_is_not_signed(pdf, tmp_path):
    pytest.importorskip("pyhanko")
    from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
    from pyhanko.sign import fields
    out = tmp_path / "blank-field.pdf"
    with open(pdf, "rb") as f:
        w = IncrementalPdfFileWriter(f)
        fields.append_signature_field(w, fields.SigFieldSpec("SealHere", on_page=0, box=(40, 40, 240, 100)))
        with open(out, "wb") as o:
            w.write(o)
    assert not Document(str(out)).signed


def _incrementally(src, dst, change):
    """Copy src to dst, then apply change(fitz document) to dst as an incremental update, which keeps the signed bytes."""
    import shutil
    shutil.copy(src, dst)
    d = fitz.open(dst)
    change(d)
    d.save(dst, incremental=True, encryption=fitz.PDF_ENCRYPT_KEEP)
    return str(dst)


def _signature_field(d):
    return int(d.xref_get_key(d.pdf_catalog(), "AcroForm/Fields")[1].strip("[]").split()[0])


def test_a_signed_field_nested_in_the_field_tree_counts(signed_pdf, tmp_path):
    # Approvals (no /FT) > Seal (/FT /Sig) > the signed widget with the /V; the type is inherited from Seal
    def nest(d):
        widget = _signature_field(d)
        group, field = d.get_new_xref(), d.get_new_xref()
        d.update_object(group, f"<</T(Approvals)/Kids[{field} 0 R]>>")
        d.update_object(field, f"<</FT/Sig/T(Seal)/Parent {group} 0 R/Kids[{widget} 0 R]>>")
        d.xref_set_key(widget, "FT", "null")
        d.xref_set_key(widget, "T", "null")
        d.xref_set_key(widget, "Parent", f"{field} 0 R")
        form = int(d.xref_get_key(d.pdf_catalog(), "AcroForm")[1].split()[0])
        d.xref_set_key(form, "Fields", f"[{group} 0 R]")
        d.xref_set_key(form, "SigFlags", "null")
    assert Document(_incrementally(signed_pdf, tmp_path / "nested.pdf", nest)).signed


def test_a_signed_pdf_without_sigflags_is_still_signed(signed_pdf, tmp_path):
    def drop_sigflags(d):
        d.xref_set_key(int(d.xref_get_key(d.pdf_catalog(), "AcroForm")[1].split()[0]), "SigFlags", "null")
    out = _incrementally(signed_pdf, tmp_path / "noflags.pdf", drop_sigflags)
    assert fitz.open(out).get_sigflags() <= 0
    assert Document(out).signed


def test_a_markup_added_incrementally_after_signing_keeps_the_pdf_signed(signed_pdf, tmp_path):
    out = _incrementally(signed_pdf, tmp_path / "later.pdf", lambda d: d[0].add_rect_annot(fitz.Rect(10, 10, 50, 50)))
    assert Document(out).signed


def test_a_signed_pdf_rewritten_by_a_save_is_no_longer_signed(signed_pdf):
    """Issue #34: a full rewrite breaks every signature, but the fields keep their /V and still looked signed."""
    doc = Document(signed_pdf)
    doc.add_rect(0, fitz.Rect(100, 100, 200, 200))
    doc.save()
    assert not Document(signed_pdf).signed


def test_a_signature_whose_byte_range_does_not_fit_the_file_is_not_counted(signed_pdf, tmp_path):
    def shift(d):
        sig = int(d.xref_get_key(_signature_field(d), "V")[1].split()[0])
        d.xref_set_key(sig, "ByteRange", "[0 10 20 30]")
    assert not Document(_incrementally(signed_pdf, tmp_path / "moved.pdf", shift)).signed


def test_csv_and_render(pdf, tmp_path):
    doc = Document(pdf)
    doc.add_length(0, [(0, 0), (72, 0)], label=False)
    doc.add_note(0, (5, 5), "hi")
    csvp = tmp_path / "m.csv"
    doc.export_csv(csvp)
    rows = csvp.read_text().splitlines()
    assert len(rows) == 3 and "Length" in rows[1]
    pix = doc.render(0, 1.5)
    assert pix.width == pytest.approx(612 * 1.5, abs=1)


def test_injected_scale_unit_falls_back_to_default_and_adds_no_action(pdf):
    evil = "ft)/A<</S/URI/URI(https://evil.example)>>/X("
    blob = {"default": {"unit": evil, "unit_per_pt": 0.01}, "pages": {}}
    with fitz.open(pdf) as d:
        d.set_metadata({"keywords": f"{TAG}-scales=" + json.dumps(blob)})
        d.saveIncr()
    doc = Document(pdf)
    assert doc.default_scale == Scale()
    doc.add_length(0, [(72, 72), (144, 72)], label=False)
    (m,) = doc.markups()
    assert doc.doc.xref_get_key(m.xref, "A") == ("null", "null")
    assert m.measurement()[2] == "ft"


@pytest.mark.parametrize("unit, unit_per_pt", [("ft", math.nan), ("ft", math.inf), ("ft", 0), ("ft", -1), ("ft)", 1)])
def test_scale_rejects_bad_values(unit, unit_per_pt):
    with pytest.raises(ValueError):
        Scale(unit, unit_per_pt)


@pytest.mark.parametrize("raw", ["(garbage)", "(length:abc:ft)", "(bogus:1:ft)", "(length:nan:ft)",
                                 "(length:1:ft/A)"])
def test_malformed_measure_is_listed_as_non_measurement(pdf, raw):
    doc = Document(pdf)
    doc.add_length(0, [(72, 72), (144, 72)], label=False)
    (m,) = doc.markups()
    with doc._operation():
        doc.doc.xref_set_key(m.xref, "OR_Measure", raw)
        doc.doc.xref_set_key(m.xref, "IT", "null")        # a length saved before OpenRevu wrote /IT and /Measure
        doc.doc.xref_set_key(m.xref, "Measure", "null")
    (m,) = doc.markups()
    assert m.measurement() is None
    assert doc.takeoff() == {}
    assert doc.takeoff_by_subject() == {}


def _count_markups_built(monkeypatch):
    """Replace core.Markup with a subclass that counts the objects built. Returns the list of page numbers."""
    import openrevu.core as core
    built = []

    class Counting(core.Markup):
        def __init__(self, annot, page_no, *a, **k):
            built.append(page_no)
            super().__init__(annot, page_no, *a, **k)
    monkeypatch.setattr(core, "Markup", Counting)
    return built


def test_markups_page_walks_only_that_page(pdf, monkeypatch):
    """Issue #10: markups(page=) and markup_at must not build a Markup for every annotation of every page."""
    d = Document(pdf)
    d.add_rect(0, fitz.Rect(100, 100, 200, 200))
    for i in range(20):
        d.add_rect(1, fitz.Rect(10 + i, 10, 60 + i, 60))
    built = _count_markups_built(monkeypatch)
    assert [m.page_no for m in d.markups(page=0)] == [0] and built == [0]
    built.clear()
    assert len(d.markups(page=1)) == 20 and set(built) == {1}
    built.clear()
    hit = d.markup_at(0, (150, 150))
    assert hit is not None and hit.page_no == 0 and built == [0]       # page 1's 20 markups are never visited
    built.clear()
    assert d.markup_at(0, (500, 500)) is None and built == [0]
    for bad in (-1, d.page_count):                                     # no such page: nothing there, as before
        assert d.markups(page=bad) == [] and d.markup_at(bad, (150, 150)) is None


# ---------- Markup.appearance ----------
def test_appearance_reads_the_colours_width_and_opacity_of_a_markup(pdf):
    doc = Document(pdf)
    doc.add_rect(0, fitz.Rect(50, 50, 150, 100), color=(1, 0, 0), width=2.5, fill=(0, 0, 1), opacity=0.5)
    a = doc.markups()[0].appearance
    assert (a.stroke, a.fill, a.width, a.opacity) == ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 2.5, 0.5)


def test_appearance_applies_the_defaults_a_viewer_applies(pdf):
    doc = Document(pdf)
    doc.add_rect(0, fitz.Rect(50, 50, 150, 100), width=1, opacity=1.0)
    doc.markups()[0].set_width(0)
    a = doc.markups()[0].appearance
    assert a.width == 1.0 and a.fill is None      # width 0 is read as 1, like the toolbar; no fill stays None
    doc.add_note(0, (200, 200), "plain note")      # an annotation with no border and no opacity of its own
    note = doc.markups()[1].appearance
    assert note.width == 1.0 and note.opacity == 1.0


def test_appearance_converts_grey_and_cmyk_colours_to_rgb(pdf):
    doc = Document(pdf)
    doc.add_rect(0, fitz.Rect(50, 50, 150, 100))
    doc.markups()[0].set_colors(stroke=[0.5], fill=[1, 0, 0, 0.5])      # one value is grey, four are CMYK
    a = doc.markups()[0].appearance
    assert a.stroke == (0.5, 0.5, 0.5)
    assert a.fill == pytest.approx((0.0, 0.5, 0.5))


@pytest.mark.parametrize("paper_in, real, unit, text", [
    (0.25, 1, "ft", "1 in = 4'-0\""),
    (0.125, 1, "ft", "1 in = 8'-0\""),
    (3 / 32, 1, "ft", "1 in = 10'-8\""),
    (1, 1, "ft", "1 in = 1'-0\""),
    (1, 6, "in", "1 in = 0'-6\""),
    (1, 1, "in", "1 in = 0'-1\""),
    (1, 100.5, "in", "1 in = 8'-4 1/2\""),
    (1, 1, "yd", "1 in = 3'-0\""),
])
def test_format_scale_imperial_reads_architecturally(paper_in, real, unit, text):
    from openrevu.core import Scale, format_scale
    assert format_scale(Scale.from_ratio(paper_in, real, unit)) == text


@pytest.mark.parametrize("paper_in, real, unit, text", [
    (1 / 25.4, 100, "mm", "1:100"),     # 1 mm on paper = 100 mm real
    (1 / 25.4, 0.05, "m", "1:50"),
    (1 / 2.54, 5, "cm", "1:5"),
    (1 / 25.4, 10000, "mm", "1:10000"),     # fixed point, not 1:1e+04
    (1 / 25.4, 250000, "mm", "1:250000"),
    (1 / 25.4, 12345, "mm", "1:12345"),
    (2 / 25.4, 1, "mm", "2:1"),             # an enlargement reads n:1, not 1:0.5
    (15 / 25.4, 10, "mm", "1.5:1"),
    (1 / 25.4, 1, "mm", "1:1"),
])
def test_format_scale_metric_reads_as_a_ratio(paper_in, real, unit, text):
    from openrevu.core import Scale, format_scale
    assert format_scale(Scale.from_ratio(paper_in, real, unit)) == text


def test_format_scale_imperial_is_always_feet_and_inches_to_a_sixteenth():
    """A dragged calibration is rarely a round scale. It still reads like a measurement does (feet_inches, 1/16 in)."""
    from openrevu.core import Scale, feet_inches, format_scale
    assert format_scale(Scale("ft", 0.2345 / 72)) == "1 in = 0'-2 13/16\""
    drag = Scale.from_calibration((0, 0), (360.4, 0), 20, "ft")         # 47.947 in of drawing per paper inch
    assert format_scale(drag) == "1 in = 3'-11 15/16\""
    assert feet_inches(drag.unit_per_pt * 72 * 12) == "3' 11 15/16\""
    assert format_scale(Scale.from_calibration((0, 0), (360, 0), 20, "ft")) == "1 in = 4'-0\""
    assert format_scale(Scale("ft", 48.0625 / 12 / 72)) == "1 in = 4'-0 1/16\""       # no inches, a fraction: the 0 stays
    assert format_scale(Scale("ft", 48.5 / 12 / 72)) == "1 in = 4'-0 1/2\""
    assert format_scale(Scale("ft", 52.0625 / 12 / 72)) == "1 in = 4'-4 1/16\""
    assert "ft" not in format_scale(Scale("yd", 1.2345 / 72)) and "yd" not in format_scale(Scale("in", 3.3 / 72))


def test_units_hold_inches_per_unit():
    from openrevu.core import UNITS
    assert UNITS["in"] == 1 and UNITS["ft"] == 12 and UNITS["yd"] == 36
    assert UNITS["mm"] == pytest.approx(1 / 25.4) and UNITS["cm"] == pytest.approx(1 / 2.54)
    assert UNITS["m"] == pytest.approx(39.3701, rel=1e-5)


def test_format_scale_none_is_not_set():
    from openrevu.core import format_scale
    assert format_scale(None) == "not set"


def test_a_scale_is_set_once_the_default_or_the_page_has_one(pdf):
    d = Document(pdf)
    assert not d.scale_is_set(0) and not d.scale_is_set(1)
    d.set_scale(Scale.from_ratio(0.25, 1, "ft"), page=0)
    assert d.scale_is_set(0) and not d.scale_is_set(1)
    d.set_scale(Scale("in", 1 / 72))                       # 1:1 in inches is a scale the user chose
    assert d.scale_is_set(1)


def test_a_page_set_to_the_unset_value_is_still_set(pdf):
    """Scale() is what an untouched page has; a page the user set to it explicitly keeps its own entry."""
    d = Document(pdf)
    d.set_scale(Scale(), page=0)
    assert d.scale_is_set(0) and not d.scale_is_set(1)


def test_scale_label_names_the_page_and_the_default_scale(pdf):
    d = Document(pdf)
    assert d.scale_label(0) == d.scale_label() == "not set"
    d.set_scale(Scale.from_ratio(0.125, 1, "ft"))
    assert d.scale_label() == d.scale_label(1) == "1 in = 8'-0\""
    d.set_scale(Scale.from_ratio(1 / 25.4, 100, "mm"), page=0)
    assert d.scale_label(0) == "1:100" and d.scale_label(1) == "1 in = 8'-0\""


def test_a_page_scale_set_to_the_unset_value_survives_a_save_and_reopen(pdf, tmp_path):
    d = Document(pdf)
    d.set_scale(Scale(), page=0)
    out = str(tmp_path / "saved.pdf")
    d.save(out)
    again = Document(out)
    assert again.scale_is_set(0) and not again.scale_is_set(1)
