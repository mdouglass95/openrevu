# Icons come from Fluent UI System Icons, 16 Regular

Status: accepted, December 2026 (#97)

## Context

OpenRevu's toolbars draw icons at 16 px. The Lucide set we used is drawn on a 24 px grid with round 2 px strokes. Scaled
to 16 px, its strokes fall between pixels and blur: in our 16 px render only 27% of inked pixels were solid. Lucide also
has no glyphs for revision clouds or for measurements, so Perimeter showed a hexagon, Area a pentagon and Count a map pin.

We compared three sets with a permissive licence on a contact sheet of every `icons.FILES` entry, at 16 px, on both
themes (attached to #97's pull request):

| Set | Licence | At 16 px |
|---|---|---|
| Fluent UI System Icons, Regular, 16 px size | MIT | Drawn for 16 px; 1 px strokes on whole pixels; crisp |
| Material Symbols Sharp, weight 300 | Apache-2.0 | Square ends, but drawn for 24/48 px and blurry at 16 px |
| Phosphor Light | MIT | Not rendered: round stroke ends and a 256 px grid, the issue asks for square ends |

## Decision

Use Fluent UI System Icons, 16 Regular, from the `@fluentui/svg-icons` npm package, version 1.1.348. Each file is
copied to `openrevu/icons_svg/` under its Fluent name without the `_16_regular` suffix, with `fill="currentColor"`
added so `icons.py` can colour it. The MIT licence text ships as `openrevu/icons_svg/LICENSE-fluent.txt`.

Fluent has no glyph for these, so we draw them ourselves as `openrevu-*.svg` on the same 16 px grid, with 1 px
square-ended strokes: Cloud, Polyline, Stamp, Squiggly, Redact, and the measurements Calibrate, Length, Perimeter,
Area, Diameter, Angle, Count and Viewport. The measurement glyphs use dimension ticks and arrows, so they read as
measurements, not as shapes. The Keep tool uses Fluent's `pin`.

`icons.py` draws a glyph at the largest whole multiple of 16 px that fits the requested size and centres it. An 18 px
label gets a sharp 16 px glyph, not a blurred one.

## Consequences

- A new icon should come from the same Fluent package, at 16 px Regular. If Fluent has no fitting glyph, draw it on
  the 16 px grid with 1 px strokes and square caps, and keep corners as separate segments: Qt leaves joined corners
  partly transparent.
- Some Fluent glyphs have round ends or diagonals, so not every pixel is solid. `tests/test_icons.py` checks that the
  set as a whole stays well above Lucide's 27%.
