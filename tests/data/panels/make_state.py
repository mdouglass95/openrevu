"""Writes the state_*.bin and geometry.bin files that tests/test_panels.py restores.

They were made by commit d2ecf55 (the code before the panel access bars). Only code with the old west-side
tab panels can write them again: check that commit out, then run
    python tests/data/panels/make_state.py tests/data/panels
Each file is what Main.closeEvent saved for one layout: the default, one with the Markups List moved to the right
and the left panel hidden, and the start page (every panel hidden)."""
import os, sys, tempfile
os.environ["OPENREVU_NO_SETTINGS"] = "1"; os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["OPENREVU_RECOVERY_DIR"] = tempfile.mkdtemp()
import fitz
from PyQt5 import QtCore, QtWidgets as W
from openrevu.gui import Main
out = sys.argv[1]
app = W.QApplication([])
d = fitz.open(); d.new_page().insert_text((72, 100), "x"); p = os.path.join(tempfile.mkdtemp(), "a.pdf"); d.save(p)

def save(name, w):
    app.processEvents()
    open(os.path.join(out, f"state_{name}.bin"), "wb").write(bytes(w.saveState()))
    if name == "default":
        open(os.path.join(out, "geometry.bin"), "wb").write(bytes(w.saveGeometry()))

w = Main(p); w.show(); w.resize(1300, 900); app.processEvents()
save("default", w)
w.left_dock.hide(); w.addDockWidget(QtCore.Qt.RightDockWidgetArea, w.d_markups); w.d_markups.show()
w.resizeDocks([w.right_dock], [380], QtCore.Qt.Horizontal); app.processEvents()
save("rearranged", w)
w.close_tab(0); app.processEvents()   # what closeEvent does before it saves: no document, docks hidden
save("start_page", w)
