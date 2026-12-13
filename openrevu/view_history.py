"""Back and forward through the views a reader jumped between. Qt-free; the canvas owns one per document."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class View:
    """Where a reader was looking: the page, the zoom (canvas pixels per PDF point) and the scroll bar values."""
    page: int
    zoom: float
    scroll: tuple[int, int]     # (horizontal, vertical)


class ViewHistory:
    """The views before and after the current one, as a browser keeps its pages.

    A jump (see Canvas.goto_page) records where the reader was and where they landed. Scrolling and zooming are not
    jumps. Going back or forward stores the live view first, so the way back returns to where the reader left off."""

    def __init__(self, limit: int = 100):
        if limit < 1:
            raise ValueError("the history must hold at least one step")
        self._views: list[View] = []
        self._at = 0
        self._limit = limit

    @property
    def can_back(self) -> bool:
        return self._at > 0

    @property
    def can_forward(self) -> bool:
        return self._at + 1 < len(self._views)

    def jump(self, origin: View, destination: View) -> None:
        if origin == destination:
            return
        if not self._views:
            self._views = [origin]
        self._views[self._at] = origin
        del self._views[self._at + 1:]
        self._views.append(destination)
        del self._views[:-(self._limit + 1)]
        self._at = len(self._views) - 1

    def back(self, current: View) -> View | None:
        return self._move(-1, current) if self.can_back else None

    def forward(self, current: View) -> View | None:
        return self._move(1, current) if self.can_forward else None

    def _move(self, step: int, current: View) -> View:
        self._views[self._at] = current
        self._at += step
        return self._views[self._at]
