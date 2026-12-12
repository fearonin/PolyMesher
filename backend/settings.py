import os
from .storage import atomic_json_read, atomic_json_write

DEFAULTS = {"theme": "system", "mergeOverflowIntoLastField": False, "storeFullCards": False}

class SettingsManager:
    def __init__(self, paths):
        self.paths = paths
        self.path = paths.settings_path
        self._data = self._load()

    def _load(self) -> dict:
        raw = atomic_json_read(self.path)
        if not isinstance(raw, dict): raw = {}
        merged = dict(DEFAULTS)
        for k, d in DEFAULTS.items():
            if k in raw and isinstance(raw[k], type(d)): merged[k] = raw[k]
        return merged

    def get(self, key, default=None): return self._data.get(key, default)

    def set(self, key, value):
        if self._data.get(key) == value: return
        self._data[key] = value
        atomic_json_write(self.path, self._data, indent=2)