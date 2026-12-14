# Manual test plan for OpenRevu (for a computer-use agent)

You are testing a desktop program, OpenRevu, by using its window like a person does:
look at the screen, click, drag, type, and judge what you see. The automatic tests (301 of them) already pass,
but **nobody has ever used the window by hand on a real screen**. That is your job. Find what feels wrong,
breaks, looks bad, or confuses a user.

OpenRevu is a free PDF markup, measurement, and review program, modelled on Bluebeam Revu.
Repository: https://github.com/vineetpadia/openrevu

## Ground rules

- **Do not change the source code.** Do not push to the repository. You test; the maintainer fixes.
- Test one thing at a time. After each step, look at the screen. Take a screenshot when something is wrong.
- Judge three things for every test: **Does it work?** (the result is correct) **Does it look right?**
  (nothing overlaps, is cut off, or is unreadable) **Is it clear?** (a new user would understand what to do).
- Write down exactly what you did and what you saw. "It did not work" is not enough.
- If a test needs something that is not installed (OCR, PDF/A), mark it **BLOCKED**, not FAIL.
- Do not report the items in "Known limits" (end of this file) as bugs.

## 1. Setup

You need Python 3.9 or later.

```
git clone https://github.com/vineetpadia/openrevu
cd openrevu
pip install -e .[test]            # installs PyMuPDF, PyQt5, numpy, scipy, pyhanko
python docs/testing/make_samples.py     # makes the sample files in ~/openrevu-test-files
openrevu                              # starts the program (or: python -m openrevu)
```

Check that it works without a window first: `openrevu --version` prints `OpenRevu 0.4.0`,
and `openrevu --selftest` prints `self-test passed: window, markup, save, reopen`.
If these fail, stop and report that. Nothing else will work.

Optional programs (tests that need them say so):

| For | Program | Check with |
|---|---|---|
| OCR (T40) | Tesseract | `tesseract --version` |
| PDF/A (T42) | Ghostscript, and veraPDF to check the result | `gs --version`, `verapdf --version` |

**Make the window large** (at least 1400 x 900). Several panels share the screen.

## 2. The sample files

`python docs/testing/make_samples.py` makes these in `~/openrevu-test-files`. `expected.json` lists the right answers.

| File | What it is |
|---|---|
| `plan_v1.pdf` | 3 sheets: **A-101** and **A-102** (two rooms and a corridor, a 2 ft x 2 ft column, a dimension line) and **S-201** (text only) |
| `plan_v2.pdf` | A later issue: S-201, A-101 (changed), A-103 (new). A-102 is gone. |
| `protected.pdf` | A copy of plan_v1. The password is `test123`. |
| `restricted.pdf` | A copy of plan_v1 that opens without a password but allows printing only (no markups, no changes). Its owner password is `owner-restricted` |
| `scanned.pdf` | A page that is only a picture of the text `INVOICE TOTAL 4500` |
| `rotated.pdf` | A sheet with a 90 degree page rotation |
| `many_pages.pdf` | 60 sheets, for speed |
| `large_sheet.pdf` | One 36 x 24 in sheet with a 1 in grid; each square is labelled with its column and row, like `12,7` |
| `form.pdf` | A page with two empty text fields |
| `signed.pdf` | A copy of plan_v1 with a digital signature (self-signed, so not trusted) |
| `tools.btx` | A Bluebeam tool set (made to the community description) with 3 usable tools and 1 stamp |

**The scale of the drawings:** 18 points = 1 foot. Every sheet has a dimension line labelled `20'-0"`. It is
360 points long, so you can calibrate the scale with it. Room 1 is about 19.9 ft x 14.9 ft = **296 sq ft**.
The column in it is 2 ft x 2 ft, so the room measured with the Fill tool is **about 291 sq ft** (accept 282 to 300).

## 3. How the window is laid out

| Part | Where | What it has |
|---|---|---|
| Menu bar | top | File, Edit, View, Document, Measure, Sign, Help |
| Main toolbar | first row | Open, Save, Undo, Redo, **Select**, **Pan**, five tool groups. Icons are 16 px in small flat buttons, drawn on a 16 px grid, so their lines are sharp. Measure tools are blue; the checked tool has a quiet fill, no border, and its icon turns the text colour. A disabled button has a dimmed icon. |
| Tool groups | in the main toolbar | **Shapes**, **Text & Review**, **Stamp & Sign**, **Insert**, **Measure**. Each is an icon-only button with a narrow chevron, no box and no text. The button shows the icon of the last tool you used. The chevron opens the list. Point at the button to read the tool name. |
| Properties toolbar | second row | Contextual. With nothing selected, it shows the file name and the page count, unless the active tool draws with these fields (Rectangle, Ellipse, Line, Arrow, Polyline, Cloud, Pen, Highlight, Text, Callout, Stamp). With a markup selected, or one of those tools active, it shows **Line:** and **Fill:** swatch buttons (each with a chevron menu), **Width:** in pt, and **Opacity:** in percent. Extra boxes appear for Stamp, Count, and Volume. The pin ("Keep tool") stays at the right end. |
| Left panel | left | a narrow access bar of five 16 px icons (point at one to see its name): **Thumbnails, Bookmarks, Search, Layers, Sheets**. The open panel's icon is highlighted. Next to the bar, the panel header shows the open panel's name in bold, a **▾** menu that lists the panels on that side, and a close button. One panel shows on a side at a time. |
| Right panel | right | the same, with three icons: **Properties, Tool Chest, Measurements** |
| Access bars | left, right, status bar row | A panel's icon is in the bar of the side the panel is on. Drag a panel's header to another side: only that panel moves, and its icon follows. Opening a panel, or dropping one on a side, closes the panel that was open on that side. A panel cannot be dropped at the top edge. A floating panel keeps its icon where it was. The bars have no hide switch: right-click a tool bar and the list has no access bar entry. |
| Markups List | bottom | the same, with one icon. Its icon sits at the left end of the status bar row, so it takes no row of its own. Its header row has a search box (magnifier, and a clear button once you type), a status filter, and the totals on the right in muted text. Rows are about 20 px tall. |
| Navigation bar | under the drawing, above the Markups List | first page, previous page, the **page box** (`A-101 (1 of 3)`: the page label, or the number when the file has no labels, and the position), next page, last page, **Back** and **Forward**, zoom out, the zoom box, zoom in, fit width, fit page. At the right end: the page size (`17.00 x 11.00 in`) and the page's scale. Widen the side panels until the centre is narrow: the page size goes first, then the scale, and no two controls overlap. It is hidden on the start page. |
| Status bar | bottom | the Markups List icon, then a message, then the pointer position on the page, then the scale. The restricted-PDF notice sits at the right when it applies. |
| Start page | centre, when no file is open | Open, New from images, recent files |
| Theme | View > Theme | **Dark** (the default) or **Light**. The change applies at once, and the choice is remembered at the next start. |

Tool keys (when the page has focus): **V** select, **H** pan, **R** rectangle, **E** ellipse, **L** line, **A** arrow,
**Y** polyline, **C** cloud, **P** pen, **T** text, **O** callout, **N** note, **I** highlight, **S** stamp,
**M** length, **K** count, **F** room fill.
Other keys: Ctrl+O open, Ctrl+S save, Ctrl+Z undo, Ctrl+Y redo, Ctrl+C / Ctrl+V / Ctrl+D copy / paste / duplicate,
Delete, Ctrl+F search, F3 next result, Ctrl+= / Ctrl+- / Ctrl+0 / Ctrl+9 zoom in / out / fit width / fit page, Ctrl+Home / Ctrl+End first / last page, Alt+Left / Alt+Right back / forward.

**A tool is used once.** After you place a markup, the program goes back to Select. The pin (Keep tool) keeps the tool.
**Count** always stays on.

## 4. The tests

For each test, record **PASS**, **FAIL**, or **BLOCKED**, and notes. "Expect" says what a correct result looks like.

### A. Start, open, close

**T01 Start page.** Start the program with no file.
Expect: a start page with *OpenRevu*, **Open PDF…**, **New from images…**, a recent-files list, and quick-start text. The Properties toolbar row is hidden until a file is open.
The side panels and their access bars are hidden. The Properties toolbar is greyed out.

**T02 Open a file.** Click **Open PDF…** and open `plan_v1.pdf`.
Expect: the file opens in a tab, fitted to the window width. The panels and their access bars appear. The navigation bar
shows `1 (1 of 3)` (or the page label) and the zoom, and the status bar shows `Scale: not set` until the page is calibrated. Close the file (tab × or Ctrl+W), then check the start page lists `plan_v1.pdf` under
*Recent files*. Double-click it: it opens again.

**T03 Two files.** Open `plan_v1.pdf` and `plan_v2.pdf`. Expect two tabs. Open `plan_v1.pdf` again: the program switches to
its tab and does not make a third. Drag tabs to reorder them.

**T04 Password.** Open `protected.pdf`. Expect a password question. Type a wrong password. Expect it to ask again, or refuse
clearly. Type `test123`. Expect it to open.

**T05 Unsaved changes.** Draw one rectangle. Expect the tab title to start with `*`. Close the tab. Expect a question with
**Save / Discard / Cancel**. Test all three. Cancel must keep the tab. Discard must close it without saving.

### B. Looking at a drawing

**T06 Zoom.** Use the zoom box (type `150`, press Enter), the **+** and **−** buttons, Ctrl+mouse wheel, **Fit width**, and
**Fit page**. Expect the zoom box in the navigation bar to follow what you do. The page must stay sharp, not blurry.
Type nonsense in the zoom box: expect the old value to come back.
Type `800`: expect `800%`; the **+** button and Ctrl+wheel also stop at 800%. Type `5`: expect `10%`, the minimum.
Ctrl+mouse wheel zooms around the mouse pointer: the word or line under the pointer stays under it. While you turn the wheel
the picture may look soft; it must turn sharp a moment after you stop. The **+** and **−** buttons and the zoom box keep
whatever is in the middle of the view in the middle.

**T06b Deep zoom on a large sheet.** Open `large_sheet.pdf`. Put the pointer on one grid label and Ctrl+wheel in until the zoom
stops growing. Expect: the label stays under the pointer, the text is sharp, and the program does not freeze or crash.
Scroll the view in all four directions with the scroll bars and the mouse wheel: the grid must stay sharp everywhere, and
scrolling may pause briefly but must not stutter all the time. Watch the program's memory in your system monitor: it must stay well under 1 GB.

**T07 Pages.** Scroll through the pages. Use the page arrows, the first and last page buttons, PgUp, PgDown, Ctrl+Home and Ctrl+End.
Expect the page box in the navigation bar to follow what you see. Type `3` in the page box and press Enter: the view goes to page 3.
Type a page label such as `a-102` (any capitals): the view goes to that page. Type nonsense, or a number past the last page: nothing moves and the old text comes back.
Click in the page box and type half a label, then scroll the page with the mouse wheel: the box keeps what you typed until you press Enter or click elsewhere.
On a short file, zoom out until every page fits, go to the last page, then delete it (Document menu): the page box moves to the new last page and no error appears.

**T07a Back and forward.** Click a thumbnail, a bookmark or a search hit, follow a link, or use the page arrows, then click **Back** (or Alt+Left).
Expect the view you left, at the same zoom and scroll position. Click **Forward** (Alt+Right) to return. Scrolling and zooming alone do not add steps.
A jump after going back drops the steps that were ahead. Each open file has its own history. Back and Forward are dimmed when there is nowhere to go.
Insert, delete, rotate or move a page, or undo one of those, after a few jumps: Back and Forward are dimmed, because the saved views name pages that moved.
Drawing a markup, undoing it, saving, and zooming leave the history alone.

**T07b Pointer position.** Move the pointer over a page. Expect `(x, y)` in the status bar, left of the scale, in inches from the page's top left corner
(on a 17 x 11 in sheet the bottom right corner reads about `(17.00, 11.00)`). Move it off the page, into the gap between pages, or out of the window: the position clears.
The scale beside it stays where it is as the numbers change length.

**T08 Thumbnails.** Open the **Thumbnails** panel. Expect a small picture of each page. Click one: the view goes to it.
Right-click a thumbnail: expect rotate, delete, insert-blank, and move options. Try **Rotate clockwise** on page 2,
then Ctrl+Z.

**T09 Search.** Press Ctrl+F. Search for `Rev one`. Expect 3 results listed, with yellow marks on the page.
Click a result: the view goes there. Press F3 for the next result. Search for something that is not there: expect `0 match(es)`.

**T10 Links and bookmarks.** Open `plan_v1.pdf`. In the **Bookmarks** panel click **Auto**: expect bookmarks `A-101`, `A-102`, `S-201`.
Click one: the view goes to that page. Choose the **Link** tool (Insert group), drag a region on page 1, type `3`. Press H (Pan), then click inside that region.
Expect the view to go to page 3 and the status bar to say so. Make another link with the address `https://example.org`:
clicking it must open your browser.

### C. Marking up

**T11 Every shape.** Use each tool in the **Shapes** group: Rectangle, Ellipse, Line, Arrow, Polyline (click points, double-click to finish),
Cloud, Pen (drag freely). Expect a live outline while you drag, and the markup on release.
Expect the tool to go back to Select after each. Expect the toolbar button to show the tool you last used.

**T12 Select, move, resize, delete.** Place a rectangle. With **Select** click it: expect a dashed box and a small square handle at the corner.
Drag it to move it. Drag the handle to resize it. Press Delete. Press Ctrl+Z: it comes back.
Click empty space: the selection goes. Drag empty space with Select: the page pans.

**T13 Properties toolbar.** With nothing selected and Select active, expect the file name and the page count (for example `plan_v1.pdf  3 pages`).
Choose Rectangle: expect **Line:**, **Fill:**, **Width:** and **Opacity:** in their place. Open the **Line:** menu:
expect standard colours, recent colours once you have used one, and **More colours…**. Choose blue.
Open the **Fill:** menu: it has the same list plus **No fill**; choose yellow. A fill of **No fill** shows a diagonal slash in its swatch.
Set Width to 5 (the box reads `5.00 pt`) and Opacity to 50% (it moves in steps of 5).
Draw a rectangle: expect these values. Now select an existing rectangle: the bar shows that rectangle's values.
Change its colour: only that rectangle changes, and the next new rectangle still uses the earlier defaults.
Pick **No fill** from the fill menu with a filled rectangle selected: the fill goes. With a rectangle that has no fill, or a Pen stroke, selected, **No fill** does nothing (the file is not marked as changed).
Select a Text or Callout box: the **Line:** and **Fill:** buttons are greyed out (a text box takes no line or fill colour here), and Width and Opacity still work.
Click empty space: the bar shows the file name again. Choose Calibrate, Length, Link or Image: the bar shows the file name, not the colour fields.

**T14 Text tools.** Use **Text** (drag a box, type text), **Callout** (a box with a leader line), and **Note** (click, type).
Expect your text on the page. Double-click a text box with Select: expect an edit box.

**T15 Text markups.** Use **Highlight**, **Underline**, **Strikeout**, and **Squiggly** over the words `Rev one` on A-101.
Expect the markup to sit exactly on the words. Select one and move it with the mouse: it must move. It cannot be resized (the status bar says why).

**T16 Stamps.** Choose **Stamp**. A box with the stamp text appears in the toolbar: pick `REVIEWED`. Click the page: expect a green
stamp with the text, your user name, and today's date. Drag to make a bigger one. Try the **Signature** tool.
In the **Tool Chest** panel, open the *Stamps* group and click `REJECTED`: the Stamp tool starts with that text.

**T17 Undo and redo.** Place three markups. Press Ctrl+Z three times, then Ctrl+Y twice. Expect each step to be correct.
The Undo button and the Edit menu must agree. Select a rectangle and click the Width up arrow ten times: the line gets thicker
at each click. One Ctrl+Z puts back the width it had before the first click. Press Ctrl+Y, save with Ctrl+S, then press
Ctrl+Z: the width goes back again (saving keeps the undo history). Edits and undo stay instant on a large raster set.

**T18 Copy and paste.** Select a rectangle. Ctrl+C, Ctrl+V: a copy appears slightly offset. Ctrl+D duplicates.
Right-click empty space and choose **Paste here**: the copy lands where you clicked.
Select a **Stamp** and press Ctrl+C: expect a message that it cannot be copied (not an error window).

**T19 Right-click menu.** Right-click a markup. Expect: Properties, Copy, Duplicate, Delete, Set status, Reply…, Add to Tool Chest….
Try **Set status** > Accepted. Try **Reply…**.

**T20 Review.** Select a markup. In the **Properties** panel set Subject, Comment, Status, and press Enter in the reply box.
Expect the **Markups List** (bottom) to show them. Click a row: the markup is selected and the view moves to it.
Use the search box and the status filter. The list follows the search box once you stop typing for a moment,
or at once when you press Enter. Click the clear button (×) in the search box: the box empties and every row is back. Click column headers to sort. Drag a column border to widen it.
Point at a long comment: expect a tooltip with the whole text.
Close the Markups List (its icon in the status bar row, or the × in its header), add a markup, then open the list again with Alt+9: the new markup is listed
and the totals line includes it.

**T20b Panel access bars.** Click each icon in the left, right and bottom access bars. Expect the panel to open, its icon
highlighted, and the header to show its name. Click the highlighted icon again: the panel collapses and the bar stays.
Open the **▾** menu in a header and pick another panel: it switches, and the bar highlight follows. Click the header's
close button: the panel closes, and its icon in the bar lights no more. Drag the Properties header onto the middle of the
left panel: only Properties moves. Its icon leaves the right bar and appears in the left bar, Tool Chest and Measurements stay
in the right bar, and Properties is the one panel shown on the left, with only its icon lit. Click each left icon in turn:
each opens in place of the last, and only its icon is lit. Drag a header near the bottom edge of the left panel, and onto
the Markups List: the same holds, one panel per side (the bottom bar is the left end of the status bar). Right-click a tool
bar and pick another panel of an open side: it opens in place of that side's panel. Drag a header
to the top edge of the window: no drop place opens there, and nothing goes wrong when you let go. Float a panel:
its icon stays where it was. The View menu lists all nine panels with Alt+1 to Alt+9: Alt+1 to Alt+4 the left panels, Alt+5 to Alt+7 Properties, Tool Chest and Measurements, Alt+8 Sheets, Alt+9 Markups List.
Show a status message (for example, save a file): the Markups List icon stays beside it. Open the Sheets panel, then minimise and
restore the window: the sheet list does not flicker or reload.
Select a markup: the **Properties** panel shows **General** and **Appearance** sections. Click a section name to fold it.
Appearance shows the line and fill colour as a swatch and a hex value ("None" when the markup has no fill), the width, and the
opacity. They match the Properties toolbar. A grey or CMYK colour shows as the RGB it draws as.
Select nothing: the panel shows only a muted "Select a markup to see its properties." Close the program with a file open
and start it again: the panels are where you left them, and open a file to see them come back. A layout saved by an earlier
version, with one dock for each side, is not restored: the panels open at the default layout, with Thumbnails, Properties and
Markups List shown.

**T21 Keep tool.** Click the pin at the right end of the Properties toolbar. Choose Rectangle and place three rectangles in a row.
Expect the tool to stay on. Click the pin again: it goes back to single use.

**T22 A straight drag.** Choose Rectangle and drag exactly horizontally. Expect a message in the status bar
("Drag a region with some width and some height…"), not an error window.

### D. Measuring

Use `plan_v1.pdf`, page 1.

**T23 Calibrate.** Open the **Measure** group, choose **Calibrate scale**. Drag along the dimension line from its left end (about x=100) to its
right end (about x=460). Type `20` and choose `ft`. Choose "This page". Expect the status bar to show `Scale: 1 in = 4'-0"` and the right end of the navigation bar to show `1 in = 4'-0"`. A drag is never exact to the point, so the scale is rounded
to 1/16 in, the same way measurements are, and may read `4'-0 1/16"` or `3'-11 15/16"`. Another page you did not calibrate shows `not set`.
Then choose **Set scale by ratio…** and enter `0.25`, `1`, `ft` for this page: both places change at once to `1 in = 4'-0"`. Metric scales read `1:100` (or `1:10000`, not `1:1e+04`),
and an enlargement such as 2 mm of paper to 1 mm real reads `2:1`.

**T24 Length, perimeter, area, angle, count.** Use **Length** (click points, double-click to finish) along the dimension line:
expect about **20 ft** and a label on the page. Between clicks a dashed line follows the pointer from the last point. Try **Perimeter**, **Area** (draw round room 1), **Rectangle area**, **Ellipse area**,
**Volume** (set *Depth* in the toolbar first), **Diameter**, **Angle** (3 clicks), and **Count** (click 5 times; type a group name such as
`Door` in the box first). Expect a label for each and correct values. Count stays on until you pick Select (press V).

**T25 Room fill.** Choose **Fill (room area)**. Click inside room 1 but away from the column (for example at 150, 400).
Expect an area of **about 291 sq ft** and a shaded polygon with the column cut out. Click on a wall line: expect a message that you must click an
open area. Click outside every room: expect "region is not enclosed".

**T26 Viewport scale.** Choose **Viewport** and drag a box around room 2. The program asks for the scale as
`paper inches : real length : unit`. Type `0.5:1:ft`. Then measure a length inside and outside the box: they must use different scales.
Rotate the page 90 degrees, then crop it so room 2 stays visible. A new length in room 2 must still use the box's scale.
Crop the page again to an area inside the box, draw a rectangle and press Ctrl+Z: a new length must still use the box's scale.

**T27 Feet and inches.** With a length on the page, open **Measure > Show feet and inches**. Expect the label to read like `20'` or `19' 11 1/2"`
(the exact value depends on where you clicked; it must not be a decimal). The Markups List follows. Switch it off: decimals again. Ctrl+Z toggles it back.

**T28 Measurements panel.** Open the **Measurements** panel. Expect the scale of the page, and a table of totals by subject.
Click **Export summary (CSV)…** and open the file in a spreadsheet.
Switch to the **Properties** panel, draw a new length, select a row in the Markups List, then switch back to **Measurements**.
Expect the new length counted in the table, and the Markups List row still selected.

**T28a Revu scales and measurements.** Open `tests/data/revu/RevuTest.pdf`, which was calibrated and measured in Bluebeam Revu.
Expect the status bar to show `Scale: 1 in = 8'-0" (viewports on page)`. Measure a length inside each of the two small viewports on the
right: it must use 1 in = 4 ft. Compare the Markups List and the **Measurements** panel with `RevuTest.csv` in the same folder: the four
Length Measurements (60', 30', 4', 1'-8"), the two Polylength Measurements (108'-3 1/2", 36'-1"), the Area Measurement (471.48 sq ft)
and one Count Measurement of 7 must match. Change the page scale, save, close and open the file again: your scale must stay.
Resize the 60' length a little: its value must stay near 60', because it keeps its own Revu scale. Then calibrate the
saved file again in Revu at a new scale and open it in OpenRevu: expect the new Revu scale. Last, open `plan_v1.pdf` and insert
`RevuTest.pdf` before page 1 (**Document > Insert pages from PDF…**). Expect the status bar on the new page 1 to show
`Scale: 1 in = 8'-0" (viewports on page)`, and the same after you save, close and open the file again.

**T28b OpenRevu scales and measurements in Revu.** Needs Bluebeam Revu. Open a blank sheet in OpenRevu. Set the default scale to
1/8" = 1'-0" and give page 2 (if any) its own scale of 1/4" = 1'-0". Add a viewport at 1" = 10'. Draw a length, a polylength and an
area, one of each outside the viewport and one length inside it. Save, and open the file in Revu. Expect Revu to show the same page
scales and the viewport. Expect the Markups List to show the lengths and the area as measurements, with values that match OpenRevu
within 0.1%. Perimeters, volumes, counts, diameters, angles and areas with cut-outs stay plain shapes in Revu. Then in OpenRevu,
recalibrate the page and resize one length: Revu must show the new OpenRevu value. Delete the viewport in Revu, save, and open the file
in OpenRevu: the viewport must be gone, and the length that was inside it must show the value Revu now gives it (Revu measures it
again at the page scale), both in the Markups List and on its label on the page. The tab title has no `*`. Save, and open the file
again: the label keeps the new value. Without Revu, open `tests/data/revu/OpenRevuRoundTrip_revu.pdf` from the repository: the label
of VL1 on page 1 must read `8.00 ft`, like its value in the Markups List.

**T29 Resize a measurement.** Select an area and drag its corner handle. Expect the label and value to change. Resize an angle.
A **Count** marker must refuse to resize and say why.

### E. Sheets and revisions

**T30 Sheets panel.** Open `plan_v1.pdf`. Open the **Sheets** panel (fifth icon on the left).
Expect three rows: `A-101`, `A-102`, `S-201`, with titles. Edit a title and a discipline (double-click the cell). Give a sheet a new number: its title stays. Try to give a sheet a number
that another sheet already has: expect a clear message and the old value back.

**T31 Revisions.** Select two rows (Ctrl+click). Click **Revision**. Enter `A`, a description, and a date such as `2026-01-15`.
Expect `A` in the *Rev* column of both, and both titles unchanged. Point at the Rev cell: a tooltip lists the history. Try the same revision name again:
expect a refusal. Try a bad date.

**T32 Index.** Click **Index**. Expect a new first page "Sheet Index" with a table. Click a row on that page with the Pan tool:
it goes to that sheet. Ctrl+Z removes the page.

**T33 Slip sheet.** In `plan_v1.pdf` draw a rectangle on A-101 and add a reply to it. Save. Click **Slip** and choose `plan_v2.pdf`,
**By sheet number**, revision name `B`. Expect: a message like "2 sheet(s) replaced, 1 added, 1 not in the new file (kept)".
A-101 now shows `Rev TWO` text **and still has your rectangle and its reply**. A-102 is unchanged. A-103 is added at the end. The Sheets
table shows revision `B` on A-101. Ctrl+Z restores the old set.

**T34 Compare.** Open `plan_v1.pdf` (saved). **Document > Compare with another PDF…**, choose `plan_v2.pdf`, **By sheet number**.
Expect a result table: A-101 changed, S-201 changed, A-103 added, A-102 removed, with percentages and word counts. **Open overlay** opens
a PDF with red and blue marks. **Save report (CSV)…** works. Repeat with **By page position**: the results are different (everything looks changed).

### F. Documents and pages

**T35 Page operations.** **Document** menu: insert a blank page, delete a page, rotate pages (`1-2`, 90), move a page, crop a page
(type four numbers), extract pages, split. Check each result. The thumbnails and the page count must follow. Ctrl+Z after each.
Select a markup on page 3, then delete page 1 and move page 2 to position 1: the markup stays selected on its new page. Delete its own
page: the selection goes.
On `plan_v1.pdf`, insert the blank page before page 1, then delete page 1: the thumbnails read 1, 2, 3, ... after each step.

**T36 Header, watermark, numbers.** Add a header/footer with `Page {page} of {pages}`, a text watermark `DRAFT`, and Bates numbers.
Expect them on every page, upright, also on `rotated.pdf`.

**T37 Redaction.** Choose **Redact** (Stamp & Sign group), drag over the words `Rev one` on A-101. Then **Document > Apply redactions** and confirm.
Search for `Rev one` on that page: it must be gone. Save and reopen: still gone.

**T38 Flatten and optimize.** **Document > Flatten markups**: the markups become part of the page and leave the list.
**File > Optimize / compress copy…** makes a smaller or equal file.

**T39 Forms.** Open `form.pdf`. **Document > Fill form field…**: choose `name`, type a value. Expect it shown in the field.

**T40 OCR** (needs Tesseract). Open `scanned.pdf`. Search for `INVOICE`: no results. **Document > OCR**. Search again: expect a result.

**T41 Layers.** Open the **Layers** panel on a file with layers (none are provided; if you have one, toggle a layer and check). Otherwise expect
"This PDF has no layers."

**T42 PDF/A** (needs Ghostscript). **File > Export as PDF/A…**, level `2b`. Expect a result message. If veraPDF is installed it says
"compliant with PDF/A-2b". If not, it says "Not validated". Open the result: it must look like the original, with the markups flattened.

**T43 Markup Summary.** Place four markups with different statuses and comments. **File > Export Markup Summary (PDF)…** (with pictures).
Expect a report: status counts, a heading per page with the sheet number, and for each markup a picture, comment, reply, and status.
Check that nothing is cut off at the page edges. Try a very long comment (paste 100 lines).

**T44 Custom columns.** Right-click the Markups List header, **Add column…**: name `Cost`, type `number`. Add another: `Trade`, type `choice`, choices `Electrical, Plumbing`.
Select a markup: expect two new fields in the **Properties** panel. Type `1234567` in Cost and press Tab: expect `1234567` (not `1.23457e+06`).
Type `abc`: expect a message and the old value back. Check the list columns and **File > Export markups list (CSV)…**.

**T45 Tool Chest.** Open the **Tool Chest** panel. Expect groups (Shapes, Text & Review, Stamp & Sign, Insert, Measure, Stamps, My Tools).
Click *Cloud*: that tool starts. Select a rectangle, click **Add selected**, name it: it appears in *My Tools*. Click it, then click the page: it is placed there.
**File > Import Bluebeam tool set (.btx)…** `tools.btx`: expect "3 tool(s) imported, 1 skipped" and a details text that explains the stamp.
The three tools appear in *My Tools* and can be placed.

**T46 Insert tools.** **Image**: choose a picture, drag a box (or click). **Snapshot**: drag a region, then paste in another program: a picture
arrives. **Copy text**: drag over text, paste in a text editor: the text arrives.

**T46b Print.** Open `plan_v1.pdf` and add a markup. Press Ctrl+P and print to a PDF file (**Print to File (PDF)** on Linux,
**Microsoft Print to PDF** on Windows, **PDF > Save as PDF** on macOS). Open the result. Expect 3 pages, each sheet filling the paper and sharp, with the markup in place.
Print again with **Pages from 2 to 3**: expect 2 pages, the status bar says "Printed 2 page(s).". Go to page 3 and print with
**Current page**: expect 1 page, page 3.
Print `many_pages.pdf` the same way. Expect a **Print** window with a progress bar and **Cancel** after half a second.
Press Cancel: printing stops within a second, and the status bar says "Printing cancelled.".
If a large-format printer or a plotter driver is installed, print a sheet on ARCH E (36 x 48 in) paper at its highest
resolution. Watch the program's memory in the system monitor: it must stay under 500 MB, and the program must not close.

### G. Saving, safety, and speed

**T47 Save and reopen.** Add markups, a measurement scale, a sheet revision, a custom column. Save. Close. Open again.
Everything must be there. Open the saved file in a **different PDF viewer**: the markups must show there too.
On Windows, open the file in a program that locks it (Bluebeam Revu, or Word's PDF view). Add a markup and press Ctrl+S.
Expect "Save failed: … is it open in another program?". Draw and undo: the tab still works, and no error dialog appears in the
next 60 seconds. Close the other program and press Ctrl+S: the save works, and no `<file>.tmp` is left.

**T47b Signed PDF.** Open `signed.pdf`. The status bar says "This PDF is digitally signed. Saving will invalidate the signatures."
Add a markup and press Ctrl+S. Expect a warning with **Save As…** (the default), **Save anyway**, and **Cancel**.
**Cancel**: nothing is saved. **Save As…**: a file dialog opens and the copy gets the markup. Open `signed.pdf` again and choose
**Sign > Verify signatures…** (Cancel the certificate question): it must say `intact` and `unchanged since signing`.
In that tab add a markup, press Ctrl+S, choose **Save anyway**: the file is overwritten, and Verify now says `MODIFIED` or
`EDITED AFTER SIGNING`. Add another markup and press Ctrl+S: no second warning.
Open a fresh copy of `signed.pdf`. Choose **File > Optimize / compress copy…** and pick `signed.pdf` itself: expect the same
warning. **Save As…** opens the file dialog again; **Cancel** writes nothing. Save encrypted copy, Save As, Extract pages,
PDF/A, Compare overlay and Markup Summary ask the same way.
Open a fresh copy of `signed.pdf`. Choose **File > Optimize / compress copy…**, pick `signed.pdf` itself and choose
**Save anyway**. Add a markup and press Ctrl+S: no signature warning, only "You replaced this file with an optimized copy…".
Save encrypted copy and PDF/A behave the same way.

**T48 Autosave and recovery.** Start the program with `OPENREVU_AUTOSAVE_SECONDS=5 openrevu`. Open a file, add two markups, wait 10 seconds.
Kill the program hard (`kill -9 <pid>`, or end the task). Start it again. Expect a question: "OpenRevu closed unexpectedly last time…".
Choose **Recover**. Expect a tab named `<file> (recovered)` with your markups. Press Ctrl+S: it asks for a file name (it must not overwrite the original silently).
Before saving, wait 10 seconds, kill it again and restart: **Recover** again still gives `<file> (recovered)`, and
Ctrl+S starts the file dialog at the original file.
With a large file (a few hundred MB) and the 5-second interval, keep drawing and panning for 30 seconds: no pause longer than
the snapshot itself, and no autosave starts while a mouse button is held down during a drag. Close the tab and choose
**Discard**, then quit: the recovery folder is empty, and the next start asks nothing.

**T49 Rotated page.** Open `rotated.pdf`. Draw a rectangle, a line, a cloud, a stamp, and a text box. Move and resize them. Search for text.
Every markup must appear **where you drew it** and move the way the mouse moves.

**T50 Speed.** Open `many_pages.pdf` (60 pages). Scroll quickly, jump to page 60, open the Sheets tab, run **Detect**.
Expect no long freezes (more than 2 seconds), and memory that does not keep growing.

**T51 Restricted PDF.** Open `restricted.pdf`. It opens without a password. Expect an orange **This PDF restricts editing**
label at the right of the status bar; point at it to read why. Switch to another tab: the label goes away. Back on
`restricted.pdf`, add a markup and press Ctrl+S. Expect a file dialog titled "Save a copy (this PDF restricts editing)".
Save as `restricted_copy.pdf`. The original `restricted.pdf` must be unchanged. Add another markup and press Ctrl+S: it saves
`restricted_copy.pdf` without asking again. Open `restricted_copy.pdf` in a different PDF viewer and look at its security
properties: it is still encrypted and still allows printing only.
If Ghostscript is installed, choose **File > Export as PDF/A…** on `restricted.pdf`. The result message ends with a warning
that the PDF/A copy does not keep this file's restrictions on printing, editing and copying.

**T51b Owner password.** Open `restricted.pdf` and add a markup. Click the orange **This PDF restricts editing** label.
Expect a password prompt titled "Owner password". Type `wrong` and press OK. Expect "That is not the owner password",
and the label and the markup stay. Choose **File > Enter owner password…** and type `owner-restricted`. Expect the label
to go away and **File > Enter owner password…** to turn grey; the markup is still there. Press Ctrl+S: it saves
`restricted.pdf` in place, without a file dialog. Open `restricted.pdf` in a different PDF viewer: it shows the markup, is
still encrypted, and still allows printing only.

**T52 File changed by another program.** Copy `plan_v1.pdf` to `shared.pdf` and open `shared.pdf`. Add a markup. In a
different PDF editor, change `shared.pdf` (add a comment or a page) and save it there. Back in OpenRevu, press Ctrl+S.
Expect a warning: "The file was changed by another program since you opened it." with **Overwrite**, **Save As…** (the
default) and **Cancel**. **Cancel**: nothing is saved, and the tab still shows unsaved changes. **Save As…**: a file dialog
opens; the copy gets your markup, and `shared.pdf` keeps the other editor's change. Open `shared.pdf` again, add a markup,
change the file in the other editor once more, press Ctrl+S and choose **Overwrite**: the file now has your markup and not
the other editor's change. Add another markup and press Ctrl+S: it saves without asking. Close the tab with unsaved changes
after another outside change, choose **Save**, then **Cancel** in the warning: the tab stays open.
Recovered work: as in T48, open `shared.pdf`, add a markup, wait for an autosave and kill the program. Change
`shared.pdf` in the other editor. Start OpenRevu, choose **Recover**, press Ctrl+S and accept `shared.pdf` in the file
dialog: expect the same warning after the dialog's "Replace?" question. If `shared.pdf` was deleted instead, it is
written without the warning.

Open `shared.pdf` again and add a markup. Choose **File > Save encrypted copy…**, give a password, and pick `shared.pdf`
itself. Press Ctrl+S. Expect the same three buttons, with the text "You replaced this file with an encrypted copy. Saving
overwrites it with the open, unencrypted document." **Cancel**: `shared.pdf` still asks for the password when you open it
in another viewer. Do the same with **Optimize / compress copy…** ("…with an optimized copy…") and **Export as PDF/A…**
("…with a PDF/A copy…"). After one of these copies, change `shared.pdf` in the other editor and press Ctrl+S: the
warning says again that another program changed the file.

Open `shared.pdf` again and add a markup. Choose **File > Save encrypted copy…**, give a password, and pick `shared.pdf`
itself. Press Ctrl+S. Expect the same three buttons, with the text "You replaced this file with an encrypted copy. Saving
overwrites it with the open, unencrypted document." **Cancel**: `shared.pdf` still asks for the password when you open it
in another viewer. Do the same with **Optimize / compress copy…** ("…with an optimized copy…") and **Export as PDF/A…**
("…with a PDF/A copy…"). After one of these copies, change `shared.pdf` in the other editor and press Ctrl+S: the
warning says again that another program changed the file.

### H. Visual and feel (look at the whole window)

Answer these as a person would. Write a sentence for each.

1. Is anything cut off, overlapping, or too small to read? (Look at the toolbars, the panel access bars and headers, the Sheets table, dialogs.)
2. Do the icons mean what they say? Point at each to read its tooltip. Which icon is the hardest to understand?
   The Measure tools should read as measurements: dimension ticks and arrows for Length, a ruler for Calibrate, tally
   marks for Count. None should look like a plain hexagon, pentagon or map pin.
3. Are the cursor shapes right? (Arrow for Select, a hand for Pan, a cross for drawing tools.)
4. Do the dialogs have clear titles and button names? Is any message confusing or too technical?
5. After 10 minutes, what slowed you down? What did you have to look for?
6. Try making the window small (1100 x 700). Does it stay usable?
7. If you have a high-resolution screen: are the page and the icons sharp?
8. What would a Bluebeam Revu user miss first?
9. Compact and consistent? Open **View > Theme > Light**, then **Dark**. In each theme, check that every toolbar button has the same size and
   padding, the arrow beside a tool group is a small chevron with no box, and no text sits beside a toolbar icon.
   Open the zoom box, the status filter and the Status box in the Properties panel: each list should have a border, even
   rows and a highlighted row. Open a tool-group list and the File menu: rows are even and the row under the pointer is highlighted.
   Nothing should be unreadable, in either theme (icons, table headers, tab bar, scroll bars, tooltips).
10. Close the program and start it again: the theme you chose comes back.
11. Menu names show no underlined letters. Hold **Alt**: one letter of each menu name is underlined, and Alt+that letter opens it.
    Release Alt: the underlines go away.

## 5. Known limits (do not report these)

- No real-time collaboration (Studio Sessions / Projects).
- Only `.btx` tool sets are imported (not `.bpx` / `.bax`). `tools.btx` was made to a community description, not exported from Revu.
- A **Count** marker has a fixed size. Highlight, underline, and strikeout markups, stamps, and measurements cannot be copied or saved as tools.
- Links to files and programs are never opened (on purpose).
- PDF/A-1 does not allow transparency; the program warns when a page loses its text. Use 2b.
- The Fill tool needs a closed boundary.
- The packaged programs do not include Tesseract, Ghostscript, or veraPDF.

## 6. Report

Save your report as `docs/testing/results/RESULTS-<date>-<your name>.md` in your clone (**do not push it**; give the file to the maintainer).
Use this layout:

```
# OpenRevu test report
Tester: <name>    Date: <date>    OpenRevu version: <openrevu --version>
Operating system / screen size / Python version:
Optional programs found: Tesseract yes/no, Ghostscript yes/no, veraPDF yes/no

## Summary
<5 lines: how it felt, the 3 worst problems, the 3 best things>

## Results
| Test | Result | Notes |
|---|---|---|
| T01 | PASS | |
| T02 | FAIL | <exactly what you did, what you saw, what you expected> screenshot: shots/T02.png |
...

## Problems found (worst first)
### 1. <short title>
- Test: T__    Severity: crash / data loss / wrong result / confusing / cosmetic
- Steps: 1. ... 2. ... 3. ...
- Expected:
- Actual:
- Screenshot:
- How often: always / sometimes

## Feel and usability (section H)
<your answers>
```

**Severity guide.** *crash*: the program closes or shows an error window. *data loss*: your work or a file is damaged or lost.
*wrong result*: a number, a file, or a position is wrong. *confusing*: it works but a user would be lost. *cosmetic*: it looks wrong.

If the program shows an "unexpected problem" window, press **Show Details** and copy the text into your report. That is a bug.
