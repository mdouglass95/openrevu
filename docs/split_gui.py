#!/usr/bin/env python3
"""One-shot, move-only split of openrevu/gui.py into the openrevu/gui/ package (issue #101).

Run it from a checkout where openrevu/gui.py is still one file:

    python docs/split_gui.py            # writes the package, removes gui.py, moves gui_ops.py to gui/ops.py
    python docs/split_gui.py --check    # only checks that PLAN covers every name in gui.py

It cuts top-level names and `Main` members out of gui.py by name (PLAN below) and writes each into its target
module, keeping every line as it was. What it adds is the scaffolding around the moved lines: a module docstring,
the imports each module needs (found by reading which names its code uses), one mixin class per area, and
`class Main(...)` listing the mixins. It drops the `# ------` section banners, which the module names replace.
The package `__init__.py` is only a docstring here; its re-exports are a hand fix in the next commit.

Review the result with `git diff --color-moved=dimmed-zebra -M`: apart from the scaffolding, only moved lines show.
Delete this script once the split has merged: it cannot run on the package it produced.
"""
from __future__ import annotations

import ast
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "openrevu" / "gui.py"
OPS_SRC = ROOT / "openrevu" / "gui_ops.py"
PKG = ROOT / "openrevu" / "gui"


@dataclass
class Module:
    path: str                       # under openrevu/gui/
    doc: str
    cls: str | None = None          # the mixin class (Main for window.py); None: plain top-level code only
    cls_doc: str = ""
    top: list[str] = field(default_factory=list)       # top-level names of gui.py that move here
    members: list[str] = field(default_factory=list)   # members of class Main that move here


PLAN = [
    Module("window.py", "The main window: the current document, the document tabs, refresh, close and drag and drop.\n"
                        "Main is built from one mixin per area; each area lives in its own module.", cls="Main",
           members=["_autosave_done", "__init__", "cv", "doc", "_canvases", "_selected", "_need_doc", "_run",
                    "_sync_central", "set_theme", "_tab_changed", "_after_change", "_title", "refresh_all", "_attach",
                    "close_tab", "closeEvent", "dragEnterEvent", "dropEvent"]),
    Module("prefs.py", "Preferences kept between runs.", top=["Prefs"]),
    Module("start_page.py", "The page shown when no document is open.", top=["StartPage"]),
    Module("tools.py", "The tool vocabulary the toolbar, the Tool Chest and the Properties bar share: groups, labels, "
                       "shortcuts, hints and stamp texts.",
           top=["TOOL_GROUPS", "LABELS", "SHORTCUTS", "PERSISTENT_TOOLS", "STAMPS", "TOOL_HINTS"]),
    Module("menus.py", "The menu bar.", cls="MenusMixin", cls_doc="Mixed into Main: the menu bar.",
           members=["_act", "_build_menus", "toggle_arch_units"]),
    Module("main_toolbar.py", "The main toolbar: tool actions and groups, zoom and page navigation.",
           cls="MainToolbarMixin", cls_doc="Mixed into Main: the main toolbar and tool selection.", top=["ZOOMS"],
           members=["_make_tool_action", "_build_toolbars", "_build_main_toolbar", "_zoom_from_box", "set_tool",
                    "_tool_done"]),
    Module("properties_bar.py", "The Properties toolbar: colour swatches, width, opacity and per-tool options.",
           cls="PropertiesBarMixin", cls_doc="Mixed into Main: the Properties toolbar.",
           members=["_build_properties_bar", "_icon_label", "_paint_swatch", "_show_tool_options", "_each_canvas",
                    "pick_stroke", "pick_fill", "_set_stroke", "_set_fill", "_set_numeric"]),
    Module("statusbar.py", "The status bar.", cls="StatusBarMixin", cls_doc="Mixed into Main: the status bar.",
           members=["_build_statusbar", "_update_status_widgets"]),
    Module("files.py", "Opening, saving, exporting and printing documents, passwords, autosave and crash recovery.",
           cls="FilesMixin", cls_doc="Mixed into Main: file handling.",
           top=["AUTOSAVE_RETRY_MS", "SIGNED_NOTICE"],
           members=["autosave_now", "_emit_autosave_done", "_autosave_finished", "_autosave_failed", "offer_recovery",
                    "open_dialog", "open", "new_from_images", "_ask_save_signed", "_ask_file_changed",
                    "_overwrites_signed_original", "_ask_pdf_path", "_save", "_saved", "save", "save_as",
                    "enter_owner_password", "save_encrypted", "optimize", "_export", "export_png", "print_doc",
                    "export_summary_pdf"]),
    Module("edit.py", "Undo, redo, copy, paste, delete and the context menus.", cls="EditMixin",
           cls_doc="Mixed into Main: editing markups.",
           members=["undo", "redo", "copy_markup", "paste_markup", "delete_selected", "build_context_menu",
                    "_canvas_menu", "_table_menu", "_reply_dialog"]),
    Module("panels/dock.py", "The side docks: tab strips, panel tabs and the order the panels are built in.",
           cls="PanelDocksMixin", cls_doc="Mixed into Main: dock and side-tab plumbing.",
           members=["_side_tabs", "_add_panel", "panel_name", "_dock", "_build_panels", "show_panel"]),
    Module("panels/thumbnails.py", "The Thumbnails panel and its page menu.", cls="ThumbnailsPanelMixin",
           cls_doc="Mixed into Main: the Thumbnails panel.",
           members=["_build_thumbs_panel", "refresh_thumbs", "_thumb_tick", "_thumb_menu"]),
    Module("panels/bookmarks.py", "The Bookmarks panel (the table of contents).", cls="BookmarksPanelMixin",
           cls_doc="Mixed into Main: the Bookmarks panel.",
           members=["_build_bookmarks_panel", "refresh_toc", "add_bookmark", "remove_bookmark"]),
    Module("panels/search.py", "The Search panel.", cls="SearchPanelMixin", cls_doc="Mixed into Main: the Search panel.",
           members=["_build_search_panel", "do_search", "_goto_hit_idx", "_goto_hit", "next_hit"]),
    Module("panels/layers.py", "The Layers panel.", cls="LayersPanelMixin", cls_doc="Mixed into Main: the Layers panel.",
           members=["_build_layers_panel", "refresh_layers", "_layer_toggled"]),
    Module("panels/sheets.py", "The Sheets panel.", cls="SheetsPanelMixin", cls_doc="Mixed into Main: the Sheets panel.",
           members=["_build_sheets_panel", "refresh_sheets", "sheets_selected_pages", "_sheet_selected", "_sheet_edited",
                    "export_sheet_csv"]),
    Module("panels/tool_chest.py", "The Tool Chest panel.", cls="ToolChestPanelMixin",
           cls_doc="Mixed into Main: the Tool Chest panel.",
           members=["_build_chest_panel", "_refresh_chest", "_chest_clicked", "chest_add", "import_btx", "chest_remove",
                    "_arm_chest"]),
    Module("panels/properties.py", "The Properties panel and the custom columns.", cls="PropertiesPanelMixin",
           cls_doc="Mixed into Main: the Properties panel and custom columns.", top=["custom_text"],
           members=["_build_properties_panel", "_load_props", "_prop", "_rebuild_custom_fields", "_commit_custom",
                    "_header_menu", "add_column_dialog", "remove_column", "_add_reply", "eventFilter"]),
    Module("panels/markups_list.py", "The Markups List and the Measurements panel that is filled with it.",
           cls="MarkupsListPanelMixin", cls_doc="Mixed into Main: the Markups List and Measurements.",
           members=["_build_measurements_panel", "_build_markups_list", "_markups_list_shown", "_measurements_shown",
                    "refresh_markups", "_refresh_markups_if_stale", "_fill_markups_list", "_table_select"]),
    Module("app.py", "Starting the application: the error hook, the self test and `main`.",
           top=["install_excepthook", "selftest", "main"]),
]

# Names that gui.py imported and the moved code may use: name -> (absolute module, name imported from it), or the
# whole import line for a plain `import`.
IMPORTED = {
    "logging": "import logging", "os": "import os", "sys": "import sys", "time": "import time",
    "fitz": "import pymupdf as fitz  # PyMuPDF",
    "QtCore": ("PyQt5", "QtCore"), "QtGui": ("PyQt5", "QtGui"), "W": ("PyQt5", "QtWidgets as W"),
    "__version__": ("openrevu", "__version__"), "theme": ("openrevu", "theme"), "recovery": ("openrevu", "recovery"),
    "PX_PER_PT": ("openrevu.canvas", "PX_PER_PT"), "ZOOM_MAX_PCT": ("openrevu.canvas", "ZOOM_MAX_PCT"),
    "ZOOM_MIN_PCT": ("openrevu.canvas", "ZOOM_MIN_PCT"), "Canvas": ("openrevu.canvas", "Canvas"),
    "STATUSES": ("openrevu.core", "STATUSES"), "Document": ("openrevu.core", "Document"),
    "FileChangedError": ("openrevu.core", "FileChangedError"), "same_file": ("openrevu.core", "same_file"),
    "unit_label": ("openrevu.core", "unit_label"), "tool_icon": ("openrevu.icons", "tool_icon"),
    "ToolChest": ("openrevu.toolchest", "ToolChest"),
    "ERRORS": ("openrevu.gui.ops", "ERRORS"), "DocumentOps": ("openrevu.gui.ops", "DocumentOps"),
    "parse_pages": ("openrevu.gui.ops", "parse_pages"),
}
LOG_LINE = "log = logging.getLogger(__name__)"
BANNER = re.compile(r"^\s*# -{5,}")


def load():
    text = SRC.read_text(encoding="utf-8")
    lines = text.splitlines()
    tree = ast.parse(text)
    return lines, tree


def node_name(n: ast.AST) -> str | None:
    if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
        return n.name
    if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
        return n.targets[0].id
    if isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
        return n.target.id
    return None


def span(n: ast.AST, lines: list[str]) -> tuple[int, int]:
    """First and last line index (0-based, inclusive): decorators and the comment lines right above are included."""
    first = min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])]) - 1
    while first > 0 and lines[first - 1].lstrip().startswith("#") and not BANNER.match(lines[first - 1]):
        first -= 1
    return first, n.end_lineno - 1


def index(lines, tree):
    top, members, main = {}, {}, None
    for n in tree.body:
        name = node_name(n)
        if isinstance(n, (ast.Import, ast.ImportFrom)) or (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant)):
            continue
        if name == "log":
            continue
        if name == "Main":
            main = n
            continue
        if name is None:
            raise SystemExit(f"line {n.lineno}: top-level statement the plan cannot name")
        top[name] = (n, span(n, lines))
    for n in main.body:
        name = node_name(n)
        if name is None:
            raise SystemExit(f"line {n.lineno}: member of Main the plan cannot name")
        members[name] = (n, span(n, lines))
    return top, members, main


def check_plan(top, members):
    planned_top = [t for m in PLAN for t in m.top]
    planned_members = [t for m in PLAN for t in m.members]
    problems = []
    for kind, have, want in (("top-level", top, planned_top), ("Main member", members, planned_members)):
        dup = {n for n in want if want.count(n) > 1}
        problems += [f"{kind} {n} is planned twice" for n in sorted(dup)]
        problems += [f"{kind} {n} is not in the plan" for n in have if n not in want]
        problems += [f"{kind} {n} is in the plan but not in gui.py" for n in want if n not in have]
    if problems:
        raise SystemExit("\n".join(problems))


def used_names(code: str) -> tuple[set[str], set[str]]:
    """Names a piece of code reads, and names it binds itself."""
    import textwrap
    tree = ast.parse(textwrap.dedent(code))
    used, bound = set(), set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Name):
            (bound if isinstance(n.ctx, (ast.Store, ast.Del)) else used).add(n.id)
        elif isinstance(n, ast.arg):
            bound.add(n.arg)
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            bound.update((a.asname or a.name).split(".")[0] for a in n.names)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            bound.add(n.name)
    return used, bound


def module_dotted(m: Module) -> str:
    return "openrevu.gui." + m.path[:-3].replace("/", ".")


def relative(m: Module, target: str) -> str:
    """The `from <this> import` prefix that reaches the absolute module `target` from module m."""
    here = module_dotted(m).split(".")[:-1]
    goal = target.split(".")
    common = 0
    while common < len(here) and common < len(goal) and here[common] == goal[common]:
        common += 1
    return "." * (len(here) - common + 1) + ".".join(goal[common:])


def clashes(code: str, owners: set[str]) -> set[str]:
    used, bound = used_names(code)
    return used & bound & owners


def build(m: Module, where: dict[str, Module], mixin_of: dict[str, Module], top, members, lines):
    """The text of one output module."""
    bodies = [(n, top[n][0], "\n".join(lines[top[n][1][0]:top[n][1][1] + 1]))
              for n in sorted(m.top, key=lambda n: top[n][1][0])]
    member_texts = ["\n".join(lines[members[n][1][0]:members[n][1][1] + 1])
                    for n in sorted(m.members, key=lambda n: members[n][1][0])]
    owners = set(IMPORTED) | set(where)
    used: set[str] = set()
    for text in [t for _, _, t in bodies] + member_texts:
        used |= used_names(text)[0]
        bad = clashes(text, owners)
        if bad:
            raise SystemExit(f"{m.path}: code binds a name that is also imported: {sorted(bad)}")
    if m.cls == "Main":
        used |= {"DocumentOps", "Canvas"} | set(mixin_of) - {"Main"}
        used.discard("Main")
    needs_log = "log" in used
    if needs_log:
        used.add("logging")

    modules: dict[str, set[str]] = {}
    plain = []
    for n in sorted(used):
        if n in IMPORTED:
            spec = IMPORTED[n]
            if isinstance(spec, str):
                plain.append(n)
            else:
                modules.setdefault(spec[0], set()).add(spec[1])
        elif n in where and where[n] is not m:
            modules.setdefault(module_dotted(where[n]), set()).add(n)
        elif n in mixin_of and mixin_of[n] is not m and n != "Main":
            modules.setdefault(module_dotted(mixin_of[n]), set()).add(n)
        elif n == "Main" and m.cls != "Main":
            modules.setdefault("openrevu.gui.window", set()).add("Main")
    std = [IMPORTED[n] for n in ("logging", "os", "sys", "time") if n in plain]
    third = [IMPORTED[n] for n in ("fitz",) if n in plain]
    if "PyQt5" in modules:
        third.append("from PyQt5 import " + ", ".join(sorted(modules.pop("PyQt5"), key=lambda x: x.split(" as ")[0])))
    local = []
    root_names = modules.pop("openrevu", None)
    if root_names:
        local.append(f"from {relative(m, 'openrevu')} import " + ", ".join(sorted(root_names)))
    for target in sorted(modules, key=lambda t: (-(len(relative(m, t)) - len(relative(m, t).lstrip("."))), relative(m, t))):
        local.append(f"from {relative(m, target)} import " + ", ".join(sorted(modules[target])))

    head = [f'"""{m.doc}"""', "from __future__ import annotations", ""]
    for block in (std, third, local):
        if block:
            head += block + [""]
    items = []                                  # (is_const, text) in file order
    if needs_log:
        items.append((True, LOG_LINE))
    for _, node, text in bodies:
        items.append((not isinstance(node, (ast.FunctionDef, ast.ClassDef)), text))
    if m.cls:
        if m.cls == "Main":
            mixins = [x.cls for x in PLAN if x.cls and x.cls != "Main"]
            import textwrap
            bases = textwrap.fill(", ".join(mixins + ["DocumentOps", "W.QMainWindow"]) + ",", width=108,
                                  initial_indent="    ", subsequent_indent="    ")
            opening = f"class Main(\n{bases}\n):\n"
        else:
            opening = f'class {m.cls}:\n    """{m.cls_doc}"""\n\n'
        items.append((False, opening + "\n\n".join(member_texts)))
    out = "\n".join(head)
    for k, (is_const, text) in enumerate(items):
        gap = 1 if (is_const and (k == 0 or items[k - 1][0])) else 2
        out += "\n" * gap + text + "\n"
    return out


def main():
    check_only = "--check" in sys.argv
    lines, tree = load()
    top, members, _ = index(lines, tree)
    check_plan(top, members)
    if check_only:
        print(f"plan covers {len(top)} top-level names and {len(members)} members of Main")
        return
    where = {t: m for m in PLAN for t in m.top}
    mixin_of = {m.cls: m for m in PLAN if m.cls}
    PKG.mkdir(exist_ok=True)
    (PKG / "panels").mkdir(exist_ok=True)
    for m in PLAN:
        text = build(m, where, mixin_of, top, members, lines)
        (PKG / m.path).write_text(text, encoding="utf-8")
    doc = ast.get_docstring(tree)
    (PKG / "__init__.py").write_text(f'"""{doc}"""\n', encoding="utf-8")
    (PKG / "panels" / "__init__.py").write_text('"""The side panels and the Markups List, one module each."""\n', encoding="utf-8")
    OPS_SRC.rename(PKG / "ops.py")
    SRC.unlink()
    print(f"wrote {len(PLAN)} modules under {PKG.relative_to(ROOT)}")
    report(lines)


def report(old_lines: list[str]):
    """Lines of gui.py that no module carries, and lines the modules have that gui.py had not: the scaffolding."""
    from collections import Counter
    old = Counter(l.strip() for l in old_lines if l.strip())
    paths = [PKG / m.path for m in PLAN] + [PKG / "__init__.py"]
    new = Counter(l.strip() for p in paths for l in p.read_text(encoding="utf-8").splitlines() if l.strip())
    gone, added = old - new, new - old
    print(f"\nlines in gui.py that moved nowhere ({sum(gone.values())}): imports, banners, class header, log")
    for l, n in sorted(gone.items()):
        print(f"  {n}x {l[:110]}")
    print(f"\nlines the modules add ({sum(added.values())}): docstrings, imports, mixin classes, log")


if __name__ == "__main__":
    main()
