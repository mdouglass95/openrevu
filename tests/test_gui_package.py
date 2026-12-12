from pathlib import Path

import openrevu.gui

PACKAGE = Path(openrevu.gui.__file__).parent
MAX_LINES = 600


def test_no_module_of_the_gui_package_grows_back_into_a_hub():
    """The window was split by area so features stop colliding in one file. Split a module that reaches the limit."""
    long = {p.relative_to(PACKAGE).as_posix(): n for p in PACKAGE.rglob("*.py")
            if (n := len(p.read_text(encoding="utf-8").splitlines())) > MAX_LINES}
    assert long == {}, f"over {MAX_LINES} lines: {long}"
