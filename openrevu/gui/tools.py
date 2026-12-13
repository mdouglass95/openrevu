"""The tool vocabulary the toolbar, the Tool Chest and the Properties bar share: groups, labels, shortcuts, hints and stamp texts."""
from __future__ import annotations

# tool groups shown as drop-down buttons (each remembers the last tool you used)
TOOL_GROUPS = {
    "Shapes": ["Rectangle", "Ellipse", "Line", "Arrow", "Polyline", "Cloud", "Pen"],
    "Text & Review": ["Text", "Callout", "Note", "Highlight", "Underline", "Strikeout", "Squiggly"],
    "Stamp & Sign": ["Stamp", "Signature", "Redact"],
    "Insert": ["Image", "Snapshot", "CopyText", "Link"],
    "Measure": ["Calibrate", "Length", "Perimeter", "Area", "Fill", "RectArea", "EllipseArea", "Volume",
                "Diameter", "Angle", "Count", "Viewport"],
}

LABELS = {"CopyText": "Copy text", "RectArea": "Rectangle area", "EllipseArea": "Ellipse area", "Fill": "Fill (room area)",
          "Calibrate": "Calibrate scale", "Length": "Length", "Viewport": "Viewport scale"}

SHORTCUTS = {"Select": "V", "Pan": "H", "Rectangle": "R", "Ellipse": "E", "Line": "L", "Arrow": "A",
             "Polyline": "Y", "Cloud": "C", "Pen": "P", "Text": "T", "Callout": "O", "Note": "N",
             "Highlight": "I", "Stamp": "S", "Length": "M", "Count": "K", "Fill": "F"}

PERSISTENT_TOOLS = {"Count"}  # these stay active after each placement

# Tools that draw with the Properties bar's line colour, fill, width and opacity (see Canvas._create_markup).
# Every other tool ignores them, so with one of those active and nothing selected the bar names the document.
STYLED_TOOLS = {"Rectangle", "Ellipse", "Line", "Arrow", "Polyline", "Cloud", "Pen", "Highlight", "Text", "Callout", "Stamp"}

STAMPS = ["APPROVED", "REVIEWED", "REJECTED", "DRAFT", "FOR CONSTRUCTION", "VOID", "AS BUILT", "CONFIDENTIAL"]

TOOL_HINTS = {
    "Select": "Click a markup to select it. Drag to move. Drag the corner handle to resize. Right-click for more.",
    "Pan": "Drag to move the page. You can also drag with the middle mouse button.",
    "Calibrate": "Drag across a dimension that you know, then enter its real length.",
    "Length": "Click each point. Double-click to finish.",
    "Perimeter": "Click each corner. Double-click to finish.",
    "Area": "Click each corner. Double-click to finish.",
    "Volume": "Click each corner. Double-click to finish. The volume uses the Depth value.",
    "Polyline": "Click each point. Double-click to finish.",
    "Angle": "Click three points. The second point is the vertex.",
    "Fill": "Click inside a closed room. Columns are subtracted.",
    "Viewport": "Drag a region that has its own scale, then enter the ratio (paper inches : real length : unit).",
    "Stamp": "Click or drag on the page to place the stamp.",
    "Image": "Click or drag on the page. You choose the picture next.",
    "Snapshot": "Drag a region. OpenRevu copies it to the clipboard as a picture.",
    "Link": "Drag a region. Then enter a web address or a page number.",
    "CopyText": "Drag over text. OpenRevu copies it to the clipboard.",
    "Redact": "Drag an area. Then use Document > Apply redactions to remove the content.",
    "Count": "Click each item to count. Set the group name in the toolbar.",
}
