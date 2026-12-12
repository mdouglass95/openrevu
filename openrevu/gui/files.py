"""Opening, saving, exporting and printing documents, passwords, autosave and crash recovery."""
from __future__ import annotations

import logging
import os
import time

from PyQt5 import QtCore, QtWidgets as W

from .. import recovery
from ..core import Document, FileChangedError, same_file
from .ops import ERRORS

log = logging.getLogger(__name__)

AUTOSAVE_RETRY_MS = 3000        # an autosave tick that meets a pressed mouse button tries again this much later

SIGNED_NOTICE = "This PDF is digitally signed. Saving will invalidate the signatures."


class FilesMixin:
    """Mixed into Main: file handling."""

    def autosave_now(self) -> int:
        """Snapshot every document with unsaved changes and queue the snapshot for writing on a background thread.
        Only one snapshot is held at a time: while one is written, the next document waits for that write to end.
        Returns how many were queued now. Only the serialization (Document._snapshot) runs here: PyMuPDF is not thread-safe.
        While a mouse button is down (a drag), the tick is put off by a few seconds."""
        if W.QApplication.mouseButtons() != QtCore.Qt.NoButton:
            if not self._autosave_retry.isActive():
                self._autosave_retry.start(AUTOSAVE_RETRY_MS)
            return 0
        n = 0
        for cv in self._canvases():
            d = cv.doc
            rid, rev = d.recovery_id, d.revision
            if not d.modified or self._autosave_rev.get(rid) == rev or rid in self._autosave_busy:
                continue             # unchanged since the last snapshot, or the previous one is still being written
            if self._autosave_busy:  # a snapshot is a whole document: keep one in memory at a time
                self._autosave_more = True
                break
            try:
                # a recovered document has no path of its own yet: its snapshot names the file it was recovered from
                fut = recovery.write_later(rid, d._snapshot(), d.path or d.suggested_path, self.tabs.tabText(self.tabs.indexOf(cv)).lstrip("*"),
                                           bool(d._password), d._disk)
            except Exception as e:   # autosave runs every minute: no failure may open a dialog each time
                self._autosave_failed(e)
                continue
            self._autosave_busy.add(rid)
            fut.add_done_callback(lambda f, rid=rid, rev=rev: self._emit_autosave_done(f, rid, rev))
            n += 1
        return n

    def _emit_autosave_done(self, fut, rid, rev):
        """Runs on the writer thread. The queued signal hands the result to the GUI thread."""
        try:
            if fut.cancelled():      # the snapshot was removed (saved or closed) before it was written
                self._autosave_done.emit(rid, None, None)
            else:
                self._autosave_done.emit(rid, rev, fut.exception())
        except RuntimeError:         # the window is already gone
            pass

    def _autosave_finished(self, rid, rev, error):
        """On the GUI thread. A failed write is retried at the next tick."""
        self._autosave_busy.discard(rid)
        if error is not None:
            self._autosave_failed(error)
        elif rev is not None:
            self._autosave_rev[rid] = rev
        if self._autosave_more:
            self._autosave_more = False
            self.autosave_now()

    def _autosave_failed(self, e: BaseException):
        log.error("Autosave failed", exc_info=e)
        self.statusBar().showMessage(f"Autosave failed: {e}")

    def offer_recovery(self) -> int:
        """After a crash: offer to restore the documents that had unsaved changes. Returns how many were restored."""
        own = {cv.doc.recovery_id for cv in self._canvases()}
        found = recovery.entries(own)
        if not found:
            return 0
        names = "\n".join(f"  {m['title']}  ({time.strftime('%Y-%m-%d %H:%M', time.localtime(m['time']))})" for m in found)
        box = W.QMessageBox(self)
        box.setWindowTitle("Recover unsaved work")
        box.setIcon(W.QMessageBox.Question)
        box.setText(f"OpenRevu closed unexpectedly last time. It saved {len(found)} document(s) with unsaved changes:\n{names}")
        restore = box.addButton("Recover", W.QMessageBox.AcceptRole)
        discard = box.addButton("Discard", W.QMessageBox.DestructiveRole)
        box.addButton("Ask me later", W.QMessageBox.RejectRole)
        box.exec_()
        if box.clickedButton() is discard:
            for m in found:
                recovery.remove(m["id"])
            return 0
        if box.clickedButton() is not restore:
            return 0
        n = 0
        for m in found:
            pw = None
            while True:
                try:
                    d = Document(m["file"], pw)
                    break
                except PermissionError:
                    pw, ok = W.QInputDialog.getText(self, "Password", f"Password for {m['title']}:", W.QLineEdit.Password)
                    if not ok:
                        d = None
                        break
                except Exception as e:   # damaged snapshot
                    W.QMessageBox.warning(self, "Recover", f"{m['title']} could not be recovered: {e}")
                    recovery.remove(m["id"])
                    d = None
                    break
            if d is None:
                continue
            # saving asks for a file name: never overwrite the snapshot or the original silently
            d.recovered_from(m.get("path"), m["disk"])
            self._attach(d, f"{m['title']} (recovered)")
            self.tabs.setTabText(self.tabs.currentIndex(), self._title())
            d.recovery_id = m["id"]              # keep the snapshot until the user saves or closes: a second crash must not lose it
            self._autosave_rev[m["id"]] = -1     # and write a fresh one (with this session's id) at the next autosave
            n += 1
        return n

    def open_dialog(self):
        ps, _ = W.QFileDialog.getOpenFileNames(self, "Open PDF", "", "PDF (*.pdf)")
        for p in ps:
            self.open(p)

    def open(self, path, password=None):
        for cv in self._canvases():
            if cv.doc.path == path:
                self.tabs.setCurrentWidget(cv)
                return
        try:
            d = Document(path, password)
        except PermissionError:
            pw, ok = W.QInputDialog.getText(self, "Password", f"Password for {os.path.basename(path)}:", W.QLineEdit.Password)
            return self.open(path, pw) if ok else None
        except Exception as e:  # unreadable or corrupt file
            return W.QMessageBox.critical(self, "Open failed", str(e))
        self.prefs.add_recent(path)
        self._attach(d, os.path.basename(path))

    def new_from_images(self):
        ps, _ = W.QFileDialog.getOpenFileNames(self, "Images", "", "Images (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)")
        if ps:
            try:
                self._attach(Document.from_images(ps), "Untitled")
            except ERRORS as e:
                W.QMessageBox.warning(self, "OpenRevu", str(e))

    def _ask_save_signed(self) -> str:
        """Saving rewrites the whole file, which breaks its digital signatures. Returns 'save_as', 'anyway' or 'cancel'."""
        box = W.QMessageBox(self)
        box.setWindowTitle("Digitally signed PDF")
        box.setIcon(W.QMessageBox.Warning)
        box.setText(SIGNED_NOTICE + " Save your changes to a new file to keep the signed original intact.")
        save_as = box.addButton("Save As…", W.QMessageBox.AcceptRole)
        anyway = box.addButton("Save anyway", W.QMessageBox.DestructiveRole)
        box.addButton("Cancel", W.QMessageBox.RejectRole)
        box.setDefaultButton(save_as)
        box.exec_()
        return {save_as: "save_as", anyway: "anyway"}.get(box.clickedButton(), "cancel")

    def _ask_file_changed(self, e: FileChangedError) -> str:
        """The file changed since it was opened or saved. Returns 'overwrite', 'save_as' or 'cancel'."""
        box = W.QMessageBox(self)
        box.setWindowTitle("File changed on disk")
        box.setIcon(W.QMessageBox.Warning)
        box.setText(e.own_write or
                    "The file was changed by another program since you opened it. Overwriting it loses those changes.")
        overwrite = box.addButton("Overwrite", W.QMessageBox.DestructiveRole)
        save_as = box.addButton("Save As…", W.QMessageBox.AcceptRole)
        box.addButton("Cancel", W.QMessageBox.RejectRole)
        box.setDefaultButton(save_as)
        box.exec_()
        return {overwrite: "overwrite", save_as: "save_as"}.get(box.clickedButton(), "cancel")

    def _overwrites_signed_original(self, d: Document, path: str) -> bool:
        """True if writing `path` would rewrite `d`'s digitally signed file, whose signatures are still intact."""
        if not (d.signed and d.path and path):
            return False
        return same_file(path, d.path)

    def _ask_pdf_path(self, title: str, start: str = "", d: Document | None = None) -> str:
        """Ask where to write a PDF made from `d` (default: the current document). If the user picks its signed original,
        warn first (see _ask_save_signed); "Save As…" asks for another file. Returns "" if cancelled."""
        while True:
            p, _ = W.QFileDialog.getSaveFileName(self, title, start, "PDF (*.pdf)")
            if not self._overwrites_signed_original(d or self.doc, p):
                return p
            choice = self._ask_save_signed()
            if choice == "anyway":
                return p
            if choice == "cancel":
                return ""

    def _save(self, d: Document) -> bool:
        in_place = bool(d.path) and not d.save_as_required
        if in_place and d.signed:
            choice = self._ask_save_signed()
            if choice == "cancel":
                return False
            in_place = choice == "anyway"
        title = "Save a copy (this PDF restricts editing)" if d.restricted else "Save"
        # a signed document's suggested path is its signed original: overwriting it is what the warning is about
        start = "" if d.signed else d.suggested_path or ""
        try:
            while True:
                p = d.path if in_place else self._ask_pdf_path(title, start, d)
                if not p:
                    return False
                try:
                    # no force after the file dialog's "Replace?": it does not know another program changed the file
                    d.save(p)
                    break
                except FileChangedError as e:
                    choice = self._ask_file_changed(e)
                    if choice == "cancel":
                        return False
                    if choice == "overwrite":
                        d.save(p, force=True)
                        break
                    in_place = False
            if not in_place:
                tab = next(i for i in range(self.tabs.count()) if getattr(self.tabs.widget(i), "doc", None) is d)
                self.tabs.setTabText(tab, os.path.basename(p))   # closing a background tab saves a doc that is not current
                self.prefs.add_recent(p)
        except ERRORS as e:
            W.QMessageBox.warning(self, "Save failed", str(e))
            return False
        self._saved(d)
        self.statusBar().showMessage("Saved")
        return True

    def _saved(self, d: Document):
        recovery.remove(d.recovery_id)
        self._autosave_rev.pop(d.recovery_id, None)

    def save(self):
        if self._need_doc():
            self.cv.select(None)  # a save renumbers objects, so drop the selection
            self._save(self.doc)
            self.cv.reload()
            self._after_change()

    def save_as(self):
        if self._need_doc():
            p = self._ask_pdf_path("Save As")
            if p:
                self.cv.select(None)
                # force: the file dialog already asked whether to replace an existing file, even this document's own
                if self._run(self.doc.save, p, force=True, msg=f"Saved {p}"):
                    self._saved(self.doc)
                    self.tabs.setTabText(self.tabs.currentIndex(), os.path.basename(p))
                    self.prefs.add_recent(p)

    def enter_owner_password(self):
        """Lift a restricted PDF's restriction with its owner password, so Save writes the file in place."""
        pw, ok = W.QInputDialog.getText(self, "Owner password", f"Owner password for {self._title().lstrip('*')}:",
                                        W.QLineEdit.Password)
        if not ok:
            return
        if not self.doc.unlock(pw):
            W.QMessageBox.warning(self, "Owner password", "That is not the owner password. The PDF still restricts editing.")
            return
        self._update_status_widgets()
        self.statusBar().showMessage("Owner password accepted: Save now writes to this file", 5000)

    def save_encrypted(self):
        if not self._need_doc():
            return
        pw, ok = W.QInputDialog.getText(self, "Encrypt", "Password to open the copy:", W.QLineEdit.Password)
        if ok and pw:
            p = self._ask_pdf_path("Save encrypted copy")
            if p:
                self._run(self.doc.save_encrypted, p, pw, msg="Encrypted copy saved")

    def optimize(self):
        if self._need_doc():
            p = self._ask_pdf_path("Optimized copy")
            if p:
                r = self._run(self.doc.optimize, p)
                if r:
                    self.statusBar().showMessage(f"{r[0]:,} to {r[1]:,} bytes")

    def _export(self, kind):
        if self._need_doc():
            p, _ = W.QFileDialog.getSaveFileName(self, "Export CSV", f"{kind}.csv", "CSV (*.csv)")
            if p:
                self._run(self.doc.export_csv if kind == "csv" else self.doc.export_summary_csv, p)

    def export_png(self):
        if self._need_doc():
            p, _ = W.QFileDialog.getSaveFileName(self, "Export PNG", "page.png", "PNG (*.png)")
            if p:
                self._run(self.doc.export_png, self.cv.current_page(), p, 200)

    def print_doc(self):
        if not self._need_doc():
            return
        from PyQt5 import QtPrintSupport as P
        from ..printing import chosen_pages, print_document
        pr = P.QPrinter(P.QPrinter.HighResolution)
        pd = P.QPrintDialog(pr, self)
        pd.setOption(P.QPrintDialog.PrintPageRange)
        pd.setOption(P.QPrintDialog.PrintCurrentPage)
        pd.setMinMax(1, self.doc.page_count)
        if pd.exec_() != W.QDialog.Accepted:
            return
        pages = chosen_pages(pr, self.doc.page_count, self.cv.current_page())
        dlg = W.QProgressDialog("Printing…", "Cancel", 0, 0, self)
        dlg.setWindowTitle("Print")
        dlg.setWindowModality(QtCore.Qt.WindowModal)   # setValue() then keeps the window and Cancel responsive
        dlg.setMinimumDuration(500)

        def progress(done, total):
            dlg.setMaximum(total)
            dlg.setValue(done)
            return not dlg.wasCanceled()
        try:
            ok = print_document(pr, self.doc, progress, pages)
        finally:
            dlg.close()
            dlg.deleteLater()
        self.statusBar().showMessage(f"Printed {len(pages)} page(s)." if ok else "Printing cancelled.")

    def export_summary_pdf(self):
        if not self._need_doc():
            return
        mode, ok = W.QInputDialog.getItem(self, "Markup Summary", "Include a picture of each markup?", ["Yes", "No"], 0, False)
        if not ok:
            return
        p = self._ask_pdf_path("Save the Markup Summary", "markup-summary.pdf")
        if p:
            n = self._run(self.doc.export_markup_summary, p, mode == "Yes")
            if n is not None:
                self.statusBar().showMessage(f"Markup Summary saved: {n} markup(s).")
