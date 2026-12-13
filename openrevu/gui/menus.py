"""The menu bar."""
from __future__ import annotations

from PyQt5 import QtGui, QtWidgets as W

from .. import __version__, theme
from ..icons import tool_icon

# Alt+number per panel. Numbers people already use stay put: Sheets, added later, took the free 8.
PANEL_KEYS = {"Thumbnails": 1, "Bookmarks": 2, "Search": 3, "Layers": 4, "Properties": 5, "Tool Chest": 6,
              "Measurements": 7, "Sheets": 8, "Markups List": 9}


class MenusMixin:
    """Mixed into Main: the menu bar."""

    def _act(self, menu, text, fn, key=None, icon=None):
        a = menu.addAction(text)
        a.triggered.connect(lambda _=False, f=fn: f())
        if key:
            a.setShortcut(QtGui.QKeySequence(key))
        if icon is not None:
            a.setIcon(icon)
        return a

    def _build_menus(self):
        mb = self.menuBar()
        f = mb.addMenu("&File")
        self._act(f, "Open…", self.open_dialog, "Ctrl+O", tool_icon("open"))
        self._act(f, "New from images…", self.new_from_images)
        self._act(f, "Save", self.save, "Ctrl+S", tool_icon("save"))
        self._act(f, "Save As…", self.save_as, "Ctrl+Shift+S")
        self._act(f, "Save encrypted copy…", self.save_encrypted)
        self.act_owner_password = self._act(f, "Enter owner password…", self.enter_owner_password)
        self.act_owner_password.setEnabled(False)   # until a restricted PDF is the current tab
        self._act(f, "Optimize / compress copy…", self.optimize)
        self._act(f, "Export as PDF/A…", self.export_pdfa)
        f.addSeparator()
        self._act(f, "Import Bluebeam tool set (.btx)…", self.import_btx)
        self._act(f, "Export page as PNG…", self.export_png)
        self._act(f, "Export Markup Summary (PDF)…", self.export_summary_pdf)
        self._act(f, "Export markups list (CSV)…", lambda: self._export("csv"))
        self._act(f, "Export measurement summary (CSV)…", lambda: self._export("summary"))
        self._act(f, "Print…", self.print_doc, "Ctrl+P", tool_icon("print"))
        f.addSeparator()
        self._act(f, "Close tab", lambda: self.close_tab(self.tabs.currentIndex()), "Ctrl+W")
        self._act(f, "Quit", self.close, "Ctrl+Q")

        e = mb.addMenu("&Edit")
        self.act_undo = self._act(e, "Undo", self.undo, "Ctrl+Z", tool_icon("undo"))
        self.act_redo = self._act(e, "Redo", self.redo, "Ctrl+Y", tool_icon("redo"))
        e.addSeparator()
        self._act(e, "Copy markup", self.copy_markup, "Ctrl+C", tool_icon("copy"))
        self._act(e, "Paste markup", self.paste_markup, "Ctrl+V")
        self._act(e, "Duplicate markup", lambda: (self.copy_markup(), self.paste_markup()), "Ctrl+D", tool_icon("duplicate"))
        self._act(e, "Delete markup", self.delete_selected, "Delete", tool_icon("delete"))
        e.addSeparator()
        self._act(e, "Find…", lambda: (self.show_panel("Search"), self.search_edit.setFocus()), "Ctrl+F", tool_icon("search"))
        self._act(e, "Next result", self.next_hit, "F3")

        v = mb.addMenu("&View")
        self._act(v, "Zoom in", lambda: self.cv and self.cv.set_zoom(self.cv.zoom * 1.25), "Ctrl+=", tool_icon("zoom-in"))
        self._act(v, "Zoom out", lambda: self.cv and self.cv.set_zoom(self.cv.zoom / 1.25), "Ctrl+-", tool_icon("zoom-out"))
        self._act(v, "Fit width", lambda: self.cv and self.cv.fit_width(), "Ctrl+0", tool_icon("fit-width"))
        self._act(v, "Fit page", lambda: self.cv and self.cv.fit_page(), "Ctrl+9", tool_icon("fit-page"))
        self._act(v, "Next page", lambda: self.cv and self.cv.goto_page(self.cv.current_page() + 1), "PgDown")
        self._act(v, "Previous page", lambda: self.cv and self.cv.goto_page(self.cv.current_page() - 1), "PgUp")
        self._act(v, "First page", lambda: self.cv and self.cv.goto_page(0), "Ctrl+Home")
        self._act(v, "Last page", lambda: self.cv and self.cv.goto_page(self.cv.doc.page_count - 1), "Ctrl+End")
        self._act(v, "Back", lambda: self.cv and self.cv.back(), "Alt+Left", tool_icon("back"))
        self._act(v, "Forward", lambda: self.cv and self.cv.forward(), "Alt+Right", tool_icon("forward"))
        v.addSeparator()
        for name in (name for area in self.panel_areas for name in area.panels):
            self._act(v, f"{name} panel", lambda n=name: self.show_panel(n), f"Alt+{PANEL_KEYS[name]}")
        v.addSeparator()
        for area in self.panel_areas:
            v.addAction(area.dock.toggleViewAction())
        v.addSeparator()
        self.theme_actions: dict[str, W.QAction] = {}
        group = W.QActionGroup(self)
        for t in theme.THEMES.values():
            a = group.addAction(t.name.capitalize())
            a.setCheckable(True)
            a.setChecked(t is theme.current())
            a.triggered.connect(lambda _=False, n=t.name: self.set_theme(n))
            self.theme_actions[t.name] = a
        v.addMenu("Theme").addActions(group.actions())

        d = mb.addMenu("&Document")
        for text, fn in (("Insert blank page…", self.insert_blank), ("Insert pages from PDF…", self.insert_pdf),
                         ("Insert image as page…", self.insert_image), ("Delete pages…", self.delete_pages),
                         ("Rotate pages…", self.rotate_pages), ("Move page…", self.move_page),
                         ("Extract pages…", self.extract_pages), ("Split document…", self.split_doc),
                         ("Crop page…", self.crop_page), ("Set page labels…", self.page_labels)):
            self._act(d, text, fn)
        d.addSeparator()
        for text, fn in (("Header / footer…", self.header_footer), ("Watermark (text)…", self.watermark),
                         ("Watermark (image)…", self.watermark_image), ("Bates numbering…", self.bates),
                         ("Flatten markups", self.flatten), ("Apply redactions", self.apply_redactions),
                         ("Redact text matches…", self.redact_text), ("OCR (needs tesseract)…", self.ocr),
                         ("Auto-bookmark sheets", self.auto_bookmarks), ("Auto-link sheet references", self.auto_links),
                         ("Properties…", self.metadata), ("Compare with another PDF…", self.compare),
                         ("Fill form field…", self.fill_form), ("Layers…", self.layers_dialog)):
            self._act(d, text, fn)

        m = mb.addMenu("&Measure")
        self._act(m, "Calibrate scale (drag a known length)", lambda: self.set_tool("Calibrate"))
        self._act(m, "Set scale by ratio…", self.scale_ratio)
        self._act(m, "Add viewport scale (drag a region)", lambda: self.set_tool("Viewport"))
        self.act_arch = self._act(m, "Show feet and inches (12' 6 1/2\")", self.toggle_arch_units)
        self.act_arch.setCheckable(True)
        self._act(m, "Show scales", self.show_scales)
        self._act(m, "Measurement summary…", self.show_summary)

        s = mb.addMenu("&Sign")
        self._act(s, "Place visual signature", lambda: self.set_tool("Signature"))
        self._act(s, "Digitally sign (PKCS#12)…", self.digital_sign)
        self._act(s, "Verify signatures…", self.verify_signatures)

        h = mb.addMenu("&Help")
        self._act(h, "About", lambda: W.QMessageBox.about(
            self, "OpenRevu", f"OpenRevu {__version__}\nFree PDF markup, measurement, and review tool.\nAGPL-3.0-or-later."))

    def toggle_arch_units(self):
        if not self._need_doc():
            return self.act_arch.setChecked(False)
        style = "feet-inches" if self.act_arch.isChecked() else "decimal"
        if self._run(self.doc.set_unit_style, style, self.doc.fraction) is not None:
            self.refresh_markups()
            self.statusBar().showMessage("Lengths in feet and inches." if style == "feet-inches" else "Decimal lengths.")
