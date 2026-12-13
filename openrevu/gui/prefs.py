"""Preferences kept between runs."""
from __future__ import annotations

import os

from PyQt5 import QtCore


class Prefs:
    """User preferences (recent files, window layout). Kept in memory when OPENREVU_NO_SETTINGS is set."""

    def __init__(self):
        self.mem = {} if os.environ.get("OPENREVU_NO_SETTINGS") else None
        self.q = None if self.mem is not None else QtCore.QSettings("OpenRevu", "OpenRevu")

    def get(self, key, default=None):
        return self.mem.get(key, default) if self.mem is not None else self.q.value(key, default)

    def set(self, key, value):
        if self.mem is not None:
            self.mem[key] = value
        else:
            self.q.setValue(key, value)

    def get_list(self, key) -> list:
        """A saved list. QSettings hands back a bare string for a one-item list and None for an empty one."""
        v = self.get(key, [])
        return [v] if isinstance(v, str) else list(v or [])

    def push_recent(self, key, value, limit: int):
        """Put `value` first in the list saved under `key`, drop its older copy and keep at most `limit` items."""
        self.set(key, ([value] + [v for v in self.get_list(key) if v != value])[:limit])

    def recent(self) -> list[str]:
        return [p for p in self.get_list("recent") if os.path.exists(p)]

    def add_recent(self, path: str):
        path = os.path.abspath(path)
        self.set("recent", ([path] + [p for p in self.recent() if p != path])[:10])     # gone files hold no slot
