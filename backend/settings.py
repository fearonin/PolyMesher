"""
PolyMesher — lightweight user settings.
"""

import os

from .storage import atomic_json_read, atomic_json_write

SETTINGS_FILE = "settings.json"

DEFAULTS = {
    "theme": "system",  # "system" | "light" | "dark"
}


class SettingsManager:
    def __init__(self, paths):
        self.paths = paths
        self.path = os.path.join(paths.base_dir, SETTINGS_FILE)
        self._data = self._load()

    def _load(self) -> dict:
        raw = atomic_json_read(self.path)
        if not isinstance(raw, dict):
            raw = {}
        merged = dict(DEFAULTS)
        for key, default in DEFAULTS.items():
            if key in raw and isinstance(raw[key], type(default)):
                merged[key] = raw[key]
        return merged

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def set(self, key: str, value) -> None:
        if self._data.get(key) == value:
            return
        self._data[key] = value
        atomic_json_write(self.path, self._data, indent=2)